"""Tests for archive indexing hooks: worker completion + transcript saves.

Uses the mock embedding provider, monkeypatched at the hook module level.
"""
import asyncio
import uuid

import pytest
from fastapi.testclient import TestClient

from app.auth import get_current_user_uuid
from app.db import get_db
from app.main import app
from app.models.sermon import Sermon
from app.models.sermon_chunk import SermonChunk
from app.models.transcription_job import TranscriptionJob
from app.services import archive_hooks
from app.services.embeddings import MockEmbeddingProvider
from app.services.transcription import _process_transcription_job, build_provider


@pytest.fixture(autouse=True)
def fast_mock_provider(monkeypatch):
    provider = MockEmbeddingProvider(delay_seconds=0.0)
    monkeypatch.setattr(archive_hooks, "build_embedding_provider", lambda: provider)
    return provider


@pytest.fixture
def client(db_session):
    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_user_uuid] = lambda: uuid.uuid4()
    yield TestClient(app)
    app.dependency_overrides.clear()


def _long_transcript(prefix: str) -> str:
    para = (
        f"{prefix} about grace and forgiveness in every season of life. "
        * 12
    )
    return f"{para}\n\n{para}"


# ---------------------------------------------------------------------------
# Worker completion hook
# ---------------------------------------------------------------------------


def test_worker_completion_indexes_sermon(db_session, monkeypatch):
    sermon = Sermon(
        created_by_user_id=uuid.uuid4(),
        title="Psalm 23",
        source_type="youtube",
        source_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        youtube_video_id="dQw4w9WgXcQ",
        transcript_status="processing",
    )
    db_session.add(sermon)
    db_session.commit()
    job = TranscriptionJob(
        id=sermon.id,
        sermon_id=sermon.id,
        provider="youtube_captions",
        status="processing",
    )
    db_session.add(job)
    db_session.commit()

    async def fake_fetch(video_id: str) -> str:
        return _long_transcript("Caption paragraph")

    monkeypatch.setattr("app.services.youtube.fetch_auto_captions", fake_fetch)

    asyncio.run(_process_transcription_job(db_session, job, build_provider()))

    chunks = db_session.query(SermonChunk).filter_by(sermon_id=sermon.id).all()
    assert chunks, "worker completion must index the fresh transcript"
    db_session.refresh(sermon)
    assert sermon.transcript_embedded_at is not None


def test_indexing_failure_does_not_break_worker(db_session, monkeypatch):
    sermon = Sermon(
        created_by_user_id=uuid.uuid4(),
        title="Psalm 23 again",
        source_type="youtube",
        source_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        youtube_video_id="dQw4w9WgXcQ",
        transcript_status="processing",
    )
    db_session.add(sermon)
    db_session.commit()
    job = TranscriptionJob(
        id=sermon.id,
        sermon_id=sermon.id,
        provider="youtube_captions",
        status="processing",
    )
    db_session.add(job)
    db_session.commit()

    async def fake_fetch(video_id: str) -> str:
        return _long_transcript("Caption paragraph")

    monkeypatch.setattr("app.services.youtube.fetch_auto_captions", fake_fetch)

    async def exploding(db, sermon):
        raise RuntimeError("embedding provider down")

    monkeypatch.setattr(archive_hooks, "index_sermon", exploding)

    asyncio.run(_process_transcription_job(db_session, job, build_provider()))

    db_session.refresh(sermon)
    db_session.refresh(job)
    assert sermon.transcript_status == "ready", (
        "transcript save must survive an indexing failure"
    )
    assert job.status == "completed"


# ---------------------------------------------------------------------------
# update_transcript (PATCH /sermons/{id}/transcript)
# ---------------------------------------------------------------------------


def test_transcript_patch_indexes_and_returns_ready(client, db_session):
    sermon = Sermon(
        created_by_user_id=uuid.uuid4(),
        title="A sermon",
        source_type="transcript",
        transcript_status="not_started",
    )
    db_session.add(sermon)
    db_session.commit()

    response = client.patch(
        f"/sermons/{sermon.id}/transcript",
        json={"transcript": _long_transcript("A fresh transcript paragraph")},
    )
    assert response.status_code == 200
    assert response.json()["transcriptStatus"] == "ready"

    chunks = db_session.query(SermonChunk).filter_by(sermon_id=sermon.id).all()
    assert chunks, "transcript save must index inline"


def test_transcript_patch_failure_still_saves(client, db_session, monkeypatch):
    sermon = Sermon(
        created_by_user_id=uuid.uuid4(),
        title="A sermon",
        source_type="transcript",
        transcript_status="not_started",
    )
    db_session.add(sermon)
    db_session.commit()

    async def exploding(db, sermon):
        raise RuntimeError("embedding provider down")

    monkeypatch.setattr(archive_hooks, "index_sermon", exploding)

    response = client.patch(
        f"/sermons/{sermon.id}/transcript",
        json={"transcript": _long_transcript("A transcript paragraph")},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["transcriptStatus"] == "ready"
    assert body["transcriptEmbeddedAt"] is None, (
        "dirty stamp must be cleared so the sweep retries"
    )


def test_transcript_patch_clears_dirty_stamp_before_indexing(client, db_session):
    from datetime import datetime, timezone

    sermon = Sermon(
        created_by_user_id=uuid.uuid4(),
        title="A sermon",
        source_type="transcript",
        transcript_status="ready",
        transcript=_long_transcript("Old transcript paragraph"),
        transcript_embedded_model="mock-embeddings",
        transcript_embedded_at=datetime.now(timezone.utc),
    )
    db_session.add(sermon)
    db_session.commit()
    assert db_session.query(SermonChunk).count() == 0

    response = client.patch(
        f"/sermons/{sermon.id}/transcript",
        json={"transcript": _long_transcript("Brand new paragraph")},
    )
    assert response.status_code == 200
    chunks = db_session.query(SermonChunk).filter_by(sermon_id=sermon.id).all()
    assert chunks, "edited transcript must be re-indexed despite fresh stamp"


# ---------------------------------------------------------------------------
# PATCH /sermons/{id} (edit form can also change the transcript)
# ---------------------------------------------------------------------------


def test_generic_patch_with_transcript_clears_dirty_stamp(client, db_session):
    from datetime import datetime, timezone

    sermon = Sermon(
        created_by_user_id=uuid.uuid4(),
        title="A sermon",
        source_type="transcript",
        transcript_status="ready",
        transcript=_long_transcript("Old paragraph"),
        transcript_embedded_model="mock-embeddings",
        transcript_embedded_at=datetime.now(timezone.utc),
    )
    db_session.add(sermon)
    db_session.commit()

    response = client.patch(
        f"/sermons/{sermon.id}",
        json={"transcript": _long_transcript("Edited paragraph")},
    )
    assert response.status_code == 200
    # Inline re-index succeeds (mock provider): new chunks + fresh stamp.
    chunks = db_session.query(SermonChunk).filter_by(sermon_id=sermon.id).all()
    assert chunks
    assert all("Old paragraph" not in c.content for c in chunks)
    body = response.json()
    assert body["transcriptEmbeddedAt"] is not None


# ---------------------------------------------------------------------------
# POST /sermons with a supplied transcript
# ---------------------------------------------------------------------------


def test_create_with_transcript_indexes_inline(client, db_session):
    response = client.post(
        "/sermons",
        json={
            "title": "A brand new sermon",
            "sourceType": "transcript",
            "transcript": _long_transcript("New sermon paragraph"),
        },
    )
    assert response.status_code == 201
    sermon_id = uuid.UUID(response.json()["id"])
    chunks = db_session.query(SermonChunk).filter_by(sermon_id=sermon_id).all()
    assert chunks, "a sermon created with a transcript must be indexed inline"


def test_create_without_transcript_does_not_index(client, db_session):
    response = client.post(
        "/sermons",
        json={
            "title": "YouTube only sermon",
            "sourceType": "youtube",
            "youtubeUrl": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        },
    )
    assert response.status_code == 201
    sermon_id = uuid.UUID(response.json()["id"])
    assert (
        db_session.query(SermonChunk).filter_by(sermon_id=sermon_id).count() == 0
    )
