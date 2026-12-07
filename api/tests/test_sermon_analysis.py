import asyncio
import uuid

import pytest
from fastapi.testclient import TestClient

from app.auth import get_current_user_uuid
from app.db import get_db
from app.main import app
from app.models.sermon import Sermon
from app.services import sermon_analysis
from app.services.sermon_analysis import (
    MAX_TOPICS,
    build_analysis_prompt,
    parse_analysis,
    sample_transcript,
)
from app.services.sermon_topics import TOPICS


@pytest.fixture
def client(db_session):
    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_user_uuid] = lambda: uuid.uuid4()
    yield TestClient(app)
    app.dependency_overrides.clear()


def _sermon(db_session, **kwargs):
    fields = {
        "created_by_user_id": uuid.uuid4(),
        "title": "A sermon",
        "source_type": "transcript",
        "transcript": "Grace and peace to you.",
        "transcript_status": "ready",
    }
    sermon = Sermon(**{**fields, **kwargs})
    db_session.add(sermon)
    db_session.commit()
    return sermon


def test_no_topic_is_a_substring_of_another():
    # The sermon list filter matches substrings, so "Faith" would also match "Saving Faith".
    lowered = [t.lower() for t in TOPICS]
    assert len(set(lowered)) == len(lowered)
    clashes = [(a, b) for a in lowered for b in lowered if a != b and a in b]
    assert clashes == []


def test_sample_keeps_short_transcripts_whole_and_caps_long_ones():
    assert sample_transcript("  short  ") == "short"
    long_text = "a" * 5_000 + "MIDDLE" + "b" * 50_000 + "END"
    sample = sample_transcript(long_text)
    assert len(sample) < 12_100
    assert sample.startswith("a") and sample.endswith("END")
    prompt = build_analysis_prompt(title="Panel: Q&A", transcript=long_text)
    assert "Panel: Q&A" in prompt["user"] and "Sovereignty of God" in prompt["system"]


def test_parse_keeps_known_topics_dedupes_and_caps():
    content = (
        '{"type": "Discussion", "topics": ["prayer", "Prayer", "Made Up", '
        '"Grace", "Joy", "Hope", "Love", "Worship", "Missions"]}'
    )
    content_type, topics = parse_analysis(content)
    assert content_type == "discussion"
    assert topics == ["Prayer", "Grace", "Joy", "Hope", "Love", "Worship"]
    assert len(topics) == MAX_TOPICS


def test_parse_rejects_unknown_type():
    with pytest.raises(RuntimeError):
        parse_analysis('{"type": "podcast", "topics": ["Prayer"]}')


def test_pasting_a_transcript_tags_the_sermon(client, db_session):
    sermon = _sermon(db_session, transcript_status="not_started", transcript=None)

    body = client.patch(f"/sermons/{sermon.id}", json={"transcript": "We pray."}).json()

    assert body["contentType"] == "sermon"
    assert body["topics"] == ["The Gospel", "Grace"]
    assert body["contentAnalyzedAt"] is not None


def test_failed_tagging_leaves_the_sermon_for_the_backfill(client, db_session, monkeypatch):
    class Exploding:
        model_name = "boom"

        async def complete(self, system, user):
            raise RuntimeError("provider down")

    monkeypatch.setattr(sermon_analysis, "build_analysis_provider", lambda model=None: Exploding())
    sermon = _sermon(db_session)

    response = client.patch(f"/sermons/{sermon.id}", json={"transcript": "New text."})

    assert response.status_code == 200
    assert response.json()["contentAnalyzedAt"] is None


def test_staff_can_set_type_and_topics(client, db_session):
    sermon = _sermon(db_session)

    body = client.patch(
        f"/sermons/{sermon.id}",
        json={"contentType": "discussion", "topics": ["Prayer", "Prayer", "Hope"]},
    ).json()

    assert body["contentType"] == "discussion"
    assert body["topics"] == ["Prayer", "Hope"]


@pytest.mark.parametrize(
    "payload", [{"contentType": "podcast"}, {"topics": ["Made Up"]}]
)
def test_patch_rejects_unknown_type_or_topic(client, db_session, payload):
    sermon = _sermon(db_session)
    assert client.patch(f"/sermons/{sermon.id}", json=payload).status_code == 422


def test_topics_endpoint_lists_the_vocabulary(client):
    assert client.get("/sermons/topics").json() == list(TOPICS)


@pytest.mark.parametrize("content_type", ["discussion", "other"])
def test_follow_up_generation_refused_for_non_sermons(client, db_session, content_type):
    sermon = _sermon(db_session, content_type=content_type)

    response = client.post(f"/sermons/{sermon.id}/follow-up/generate")

    assert response.status_code == 409
    assert "only for sermons" in response.json()["detail"]


@pytest.mark.parametrize("content_type", ["sermon", None])
def test_follow_up_generation_allowed_for_sermons_and_unclassified(
    client, db_session, monkeypatch, content_type
):
    from app.routers import sermons as sermons_router

    class FakeFollowUp:
        provider_name = "fake"
        model_name = "fake"

        async def generate(self, **kwargs):
            return {"subject": "Subject", "body": "Body"}

    monkeypatch.setattr(sermons_router, "build_follow_up_provider", lambda: FakeFollowUp())
    sermon = _sermon(db_session, content_type=content_type)

    response = client.post(f"/sermons/{sermon.id}/follow-up/generate")

    assert response.status_code == 200, response.text


def test_analyze_sermon_skips_sermons_without_a_ready_transcript(db_session):
    sermon = _sermon(db_session, transcript_status="failed")
    asyncio.run(
        sermon_analysis.analyze_sermon(db_session, sermon, sermon_analysis.MockAnalysisProvider())
    )
    assert sermon.content_type is None and sermon.content_analyzed_at is None
