"""Server-side enforcement of the human-approval rule for AI follow-ups."""

import uuid

import pytest
from fastapi.testclient import TestClient

from app.auth import get_current_user_uuid
from app.db import get_db
from app.main import app


@pytest.fixture
def client(db_session):
    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_user_uuid] = lambda: uuid.uuid4()
    yield TestClient(app)
    app.dependency_overrides.clear()


def _sermon(db_session, ai_draft_status="approved", email_status="ready"):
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
        email_status=email_status,
    )
    db_session.add(sermon)
    db_session.commit()
    return sermon


def _send_payload(sermon):
    return {
        "sermonId": str(sermon.id),
        "audience": "email_list",
        "emails": "ada@example.com",
    }


def test_send_rejected_when_draft_not_approved(client, db_session):
    from app.models.follow_up_send import FollowUpSend

    sermon = _sermon(db_session, ai_draft_status="draft_ready", email_status="draft")
    response = client.post("/sends", json=_send_payload(sermon))

    assert response.status_code == 409
    assert "Approve" in response.json()["detail"]
    assert db_session.query(FollowUpSend).count() == 0


def test_send_created_from_approved_snapshot(client, db_session, monkeypatch):
    sermon = _sermon(db_session)
    monkeypatch.setattr(
        "app.services.sends.send_follow_up_email",
        lambda **_kwargs: None,
    )
    response = client.post("/sends", json=_send_payload(sermon))

    assert response.status_code == 201
    assert response.json()["status"] == "sent"
    assert response.json()["subject"] == "A thought from Sunday"


@pytest.mark.parametrize(
    "change",
    [{"followUpBody": "Edited body after approval."}, {"followUpSubject": "Edited subject"}],
)
def test_editing_approved_draft_sends_it_back_to_review(client, db_session, change):
    sermon = _sermon(db_session)
    response = client.patch(f"/sermons/{sermon.id}", json=change)

    assert response.status_code == 200
    assert response.json()["aiDraftStatus"] == "draft_ready"
    assert response.json()["emailStatus"] == "draft"


def test_saving_unchanged_approved_draft_keeps_approval(client, db_session):
    sermon = _sermon(db_session)
    response = client.patch(
        f"/sermons/{sermon.id}",
        json={"followUpSubject": "A thought from Sunday", "followUpBody": "Thank you for worshipping with us."},
    )

    assert response.status_code == 200
    assert response.json()["aiDraftStatus"] == "approved"


def test_edit_and_approve_in_one_request_stays_approved(client, db_session):
    """The Approve button sends the current text together with aiDraftStatus=approved."""
    sermon = _sermon(db_session, ai_draft_status="approved")
    response = client.patch(
        f"/sermons/{sermon.id}",
        json={"followUpBody": "Final wording staff approved.", "aiDraftStatus": "approved", "emailStatus": "ready"},
    )

    assert response.status_code == 200
    assert response.json()["aiDraftStatus"] == "approved"
    assert response.json()["followUpBody"] == "Final wording staff approved."
