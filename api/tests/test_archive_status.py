import uuid
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from app.auth import get_current_user_uuid
from app.config import get_settings
from app.db import get_db
from app.main import app
from app.models.sermon import Sermon


@pytest.fixture
def client(db_session):
    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_user_uuid] = lambda: uuid.uuid4()
    yield TestClient(app)
    app.dependency_overrides.clear()


def _sermon(db_session, title, *, model=None, status="ready", transcript="Text."):
    sermon = Sermon(
        created_by_user_id=uuid.uuid4(),
        title=title,
        source_type="transcript",
        transcript=transcript,
        transcript_status=status,
        transcript_embedded_at=datetime.now(timezone.utc) if model else None,
        transcript_embedded_model=model,
    )
    db_session.add(sermon)
    db_session.commit()
    return sermon


def test_archive_status_and_list_flag_use_the_current_model(client, db_session):
    current = get_settings().embedding_model
    _sermon(db_session, "current", model=current)
    _sermon(db_session, "old model", model="some-old-model")
    _sermon(db_session, "never indexed")
    _sermon(db_session, "no transcript", status="not_started", transcript=None)

    assert client.get("/archive/status").json() == {"indexed": 1, "total": 3}

    flags = {s["title"]: s["archiveIndexed"] for s in client.get("/sermons").json()}
    assert flags == {
        "current": True,
        "old model": False,
        "never indexed": False,
        "no transcript": False,
    }


def test_single_sermon_includes_passage_count(client, db_session):
    from app.models.sermon_chunk import SermonChunk

    sermon = _sermon(db_session, "with chunks", model=get_settings().embedding_model)
    for i in range(2):
        db_session.add(
            SermonChunk(
                sermon_id=sermon.id,
                chunk_index=i,
                content="text",
                char_start=0,
                char_end=4,
                embedding_model="mock",
                embedding=[0.0] * 1536,
            )
        )
    db_session.commit()

    body = client.get(f"/sermons/{sermon.id}").json()
    assert body["archivePassages"] == 2
    assert body["archiveIndexed"] is True
    assert client.get("/sermons").json()[0]["archivePassages"] is None
