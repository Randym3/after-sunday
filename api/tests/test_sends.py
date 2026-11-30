import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.auth import get_current_user_uuid
from app.db import get_db
from app.main import app
from app.services.settings_store import DB_CHURCH_GROUP_EMAIL, set_setting
from app.services.sends import SNAPSHOT_CHANGED_ERROR, dispatch_due_sends, dispatch_send


@pytest.fixture
def client(db_session):
    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_user_uuid] = lambda: uuid.uuid4()
    yield TestClient(app)
    app.dependency_overrides.clear()


def _sermon(db_session, ai_draft_status="approved"):
    from app.models.sermon import Sermon

    sermon = Sermon(
        created_by_user_id=uuid.uuid4(),
        title="A sermon",
        source_type="transcript",
        transcript="Grace and peace to you.",
        transcript_status="ready",
        follow_up_subject="A thought from Sunday",
        follow_up_body="Thank you for worshipping with us.",
        ai_draft_status=ai_draft_status,
        email_status="ready" if ai_draft_status == "approved" else "draft",
    )
    db_session.add(sermon)
    db_session.commit()
    return sermon


def _scheduled_payload(sermon, send_at=None):
    return {
        "sermonId": str(sermon.id),
        "audience": "email_list",
        "emails": "Ada@example.com, ada@example.com\nlee@example.com",
        "sendAt": (send_at or datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
    }


def test_send_now_deduplicates_and_sends_one_email_per_address(
    client, db_session, monkeypatch
):
    calls = []
    monkeypatch.setattr(
        "app.services.sends.send_follow_up_email",
        lambda **kwargs: calls.append(kwargs),
    )

    response = client.post(
        "/sends",
        json={
            "sermonId": str(_sermon(db_session).id),
            "audience": "email_list",
            "emails": "Ada@example.com, ada@example.com lee@example.com",
        },
    )

    assert response.status_code == 201
    assert response.json()["status"] == "sent"
    assert response.json()["recipients"] == ["ada@example.com", "lee@example.com"]
    assert [call["to"] for call in calls] == ["ada@example.com", "lee@example.com"]


@pytest.mark.parametrize("emails", ["not-an-email", "   ", "a@example.com, nope"])
def test_invalid_or_empty_email_list_is_rejected_before_save(client, db_session, emails):
    from app.models.follow_up_send import FollowUpSend

    sermon = _sermon(db_session)
    response = client.post(
        "/sends",
        json={
            "sermonId": str(sermon.id),
            "audience": "email_list",
            "emails": emails,
        },
    )

    assert response.status_code == 422
    assert db_session.query(FollowUpSend).count() == 0


def test_church_group_sends_once_to_configured_address(client, db_session, monkeypatch):
    calls = []
    set_setting(db_session, DB_CHURCH_GROUP_EMAIL, "group@example.com")
    db_session.commit()
    monkeypatch.setattr(
        "app.services.sends.send_follow_up_email",
        lambda **kwargs: calls.append(kwargs),
    )

    response = client.post(
        "/sends",
        json={
            "sermonId": str(_sermon(db_session).id),
            "audience": "church_group",
        },
    )

    assert response.status_code == 201
    assert response.json()["recipients"] == ["group@example.com"]
    assert [call["to"] for call in calls] == ["group@example.com"]


def test_scheduled_send_waits_until_due_then_dispatches(
    client, db_session, monkeypatch
):
    calls = []
    monkeypatch.setattr(
        "app.services.sends.send_follow_up_email",
        lambda **kwargs: calls.append(kwargs),
    )
    sermon = _sermon(db_session)
    response = client.post("/sends", json=_scheduled_payload(sermon))
    send_id = response.json()["id"]

    assert response.json()["status"] == "scheduled"
    assert calls == []

    from app.models.follow_up_send import FollowUpSend

    send = db_session.get(FollowUpSend, uuid.UUID(send_id))
    send.send_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db_session.commit()
    assert dispatch_due_sends(db_session) == 1
    assert db_session.get(FollowUpSend, uuid.UUID(send_id)).status == "sent"
    assert len(calls) == 2


def test_scheduled_send_fails_if_draft_changed_after_scheduling(
    client, db_session, monkeypatch
):
    calls = []
    monkeypatch.setattr(
        "app.services.sends.send_follow_up_email",
        lambda **kwargs: calls.append(kwargs),
    )
    sermon = _sermon(db_session)
    response = client.post("/sends", json=_scheduled_payload(sermon))
    send_id = uuid.UUID(response.json()["id"])

    sermon.follow_up_body = "Edited after scheduling."
    from app.models.follow_up_send import FollowUpSend

    stored_send = db_session.get(FollowUpSend, send_id)
    stored_send.send_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db_session.commit()
    dispatch_due_sends(db_session)

    failed = db_session.get(FollowUpSend, send_id)
    assert failed.status == "failed"
    assert failed.error == SNAPSHOT_CHANGED_ERROR
    assert calls == []


def test_cancel_only_works_while_scheduled(client, db_session, monkeypatch):
    sermon = _sermon(db_session)
    scheduled = client.post("/sends", json=_scheduled_payload(sermon))
    send_id = scheduled.json()["id"]
    canceled = client.post(f"/sends/{send_id}/cancel")
    assert canceled.status_code == 200
    assert canceled.json()["status"] == "canceled"
    assert client.post(f"/sends/{send_id}/cancel").status_code == 409

    monkeypatch.setattr("app.services.sends.send_follow_up_email", lambda **_kwargs: None)
    sent = client.post(
        "/sends",
        json={
            "sermonId": str(sermon.id),
            "audience": "email_list",
            "emails": "sent@example.com",
        },
    )
    assert client.post(f"/sends/{sent.json()['id']}/cancel").status_code == 409


def test_dispatcher_never_sends_same_send_twice(client, db_session, monkeypatch):
    calls = []
    monkeypatch.setattr(
        "app.services.sends.send_follow_up_email",
        lambda **kwargs: calls.append(kwargs),
    )
    sermon = _sermon(db_session)
    response = client.post("/sends", json=_scheduled_payload(sermon))
    send_id = uuid.UUID(response.json()["id"])
    from app.models.follow_up_send import FollowUpSend

    stored_send = db_session.get(FollowUpSend, send_id)
    stored_send.send_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db_session.commit()
    assert dispatch_send(db_session, send_id) is not None
    assert dispatch_send(db_session, send_id) is None
    assert len(calls) == 2


def test_partial_failure_records_failed_recipients(client, db_session, monkeypatch):
    def send(**kwargs):
        if kwargs["to"] == "fail@example.com":
            raise RuntimeError("provider rejected address")

    monkeypatch.setattr("app.services.sends.send_follow_up_email", send)
    response = client.post(
        "/sends",
        json={
            "sermonId": str(_sermon(db_session).id),
            "audience": "email_list",
            "emails": "ok@example.com fail@example.com",
        },
    )

    assert response.status_code == 201
    assert response.json()["status"] == "partly_failed"
    assert response.json()["failedRecipients"] == ["fail@example.com"]
    assert "provider rejected address" in response.json()["error"]
