"""Tests for the archive Q&A service and POST /archive/ask endpoint."""
import asyncio
import uuid

import pytest
from fastapi.testclient import TestClient

from app.auth import get_current_user_uuid
from app.db import get_db
from app.main import app
from app.models.sermon import Sermon
from app.services import archive_qa
from app.services.archive_qa import (
    ArchiveAnswer,
    build_answer_prompt,
    extract_citation_numbers,
    parse_answer,
)
from app.services.sermon_index import SearchHit


def _hit(n: int, title: str = "The Calming of the Storm") -> SearchHit:
    return SearchHit(
        sermon_id=uuid.uuid4(),
        chunk_index=0,
        title=title,
        preacher="Randy Meneses",
        preached_at=None,
        scripture_reference="Mark 4:35–41",
        content=f"Excerpt {n} about the storm.",
        char_start=0,
        char_end=25,
        score=0.5,
    )


# ---------------------------------------------------------------------------
# Prompt building
# ---------------------------------------------------------------------------


def test_build_answer_prompt_numbers_excerpts():
    prompt = build_answer_prompt(
        question="What has the pastor said about fear?",
        hits=[_hit(1), _hit(2)],
    )
    assert "[1]" in prompt["user"] and "[2]" in prompt["user"]
    assert "Excerpt 1 about the storm." in prompt["user"]
    assert "The Calming of the Storm" in prompt["user"]
    assert "Randy Meneses" in prompt["user"]
    assert "What has the pastor said about fear?" in prompt["user"]
    assert prompt["system"] == archive_qa.SYSTEM_PROMPT


def test_system_prompt_forbids_invention_and_requires_citations():
    assert "ONLY the numbered sermon excerpts" in archive_qa.SYSTEM_PROMPT
    assert "never invent" in archive_qa.SYSTEM_PROMPT


# ---------------------------------------------------------------------------
# Answer parsing + citation filtering
# ---------------------------------------------------------------------------


def test_parse_answer_plain_json():
    assert parse_answer('{"answer": "Hello [1]."}') == "Hello [1]."


def test_parse_answer_tolerates_fences():
    assert parse_answer('```json\n{"answer": "Hi"}\n```') == "Hi"


def test_parse_answer_rejects_garbage():
    with pytest.raises(RuntimeError):
        parse_answer("not json at all")


def test_extract_citation_numbers_filters_invalid():
    text = "The storm [1] calmed [2]. Later [99] and [abc] appear."
    assert extract_citation_numbers(text, valid={1, 2, 3}) == [1, 2]


def test_extract_citation_numbers_dedupes_ordered():
    text = "See [2] then [1] then [2] again."
    assert extract_citation_numbers(text, valid={1, 2}) == [2, 1]


# ---------------------------------------------------------------------------
# ask_archive (provider mocked)
# ---------------------------------------------------------------------------


def test_ask_archive_short_circuits_on_zero_hits(db_session, monkeypatch):
    asked = False

    class SpyProvider:
        provider_name = "mock"
        model_name = "mock"

        async def complete(self, system, user):
            nonlocal asked
            asked = True
            return '{"answer": "should not be called"}'

    monkeypatch.setattr(archive_qa, "build_answer_provider", lambda: SpyProvider())
    monkeypatch.setattr(
        archive_qa,
        "search_archive",
        lambda db, **kw: _async_return([]),
    )

    answer = asyncio.run(archive_qa.ask_archive(db_session, question="anything"))
    assert asked is False
    assert answer.answer == archive_qa.NO_HITS_ANSWER
    assert answer.citations == []
    assert answer.retrieved == 0


def test_ask_archive_filters_citations_and_attaches_hits(db_session, monkeypatch):
    hit1, hit2 = _hit(1), _hit(2)

    class FakeProvider:
        provider_name = "fake"
        model_name = "fake-model"

        async def complete(self, system, user):
            return '{"answer": "He said be calm [1]. Also [7] is invalid."}'

    monkeypatch.setattr(archive_qa, "build_answer_provider", lambda: FakeProvider())
    monkeypatch.setattr(
        archive_qa, "search_archive", lambda db, **kw: _async_return([hit1, hit2])
    )

    answer = asyncio.run(archive_qa.ask_archive(db_session, question="fear?"))
    assert answer.answer == "He said be calm [1]. Also [7] is invalid."
    assert [c.excerpt for c in answer.citations] == [hit1.content]
    assert answer.citations[0].sermon_id == hit1.sermon_id
    assert answer.retrieved == 2


def test_ask_archive_maps_provider_errors(db_session, monkeypatch):
    class ExplodingProvider:
        provider_name = "fake"
        model_name = "fake-model"

        async def complete(self, system, user):
            raise RuntimeError("provider down")

    monkeypatch.setattr(
        archive_qa, "build_answer_provider", lambda: ExplodingProvider()
    )
    monkeypatch.setattr(
        archive_qa, "search_archive", lambda db, **kw: _async_return([_hit(1)])
    )
    with pytest.raises(RuntimeError, match="provider down"):
        asyncio.run(archive_qa.ask_archive(db_session, question="fear?"))


def _async_return(value):
    future: asyncio.Future = asyncio.Future()
    future.set_result(value)
    return future


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------


@pytest.fixture
def client(db_session):
    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_user_uuid] = lambda: uuid.uuid4()
    yield TestClient(app)
    app.dependency_overrides.clear()


def _seed_ready_sermon(db_session, transcript: str) -> uuid.UUID:
    sermon = Sermon(
        created_by_user_id=uuid.uuid4(),
        title="The Calming of the Storm",
        preacher="Randy Meneses",
        scripture_reference="Mark 4:35–41",
        source_type="transcript",
        transcript_status="ready",
        transcript=transcript,
    )
    db_session.add(sermon)
    db_session.commit()
    return sermon.id


def _index_sermon(db_session, sermon) -> None:
    from app.services.embeddings import MockEmbeddingProvider
    from app.services.sermon_index import index_sermon

    asyncio.run(
        index_sermon(
            db_session, sermon, provider=MockEmbeddingProvider(delay_seconds=0.0)
        )
    )  # type: ignore[attr-defined]


def test_endpoint_requires_auth():
    from fastapi.testclient import TestClient as TC

    with TC(app) as c:
        response = c.post("/archive/ask", json={"question": "fear?"})
    assert response.status_code in (401, 403)


def test_endpoint_rejects_blank_question(client):
    response = client.post("/archive/ask", json={"question": "   "})
    assert response.status_code == 422


def test_endpoint_rejects_overlong_question(client):
    response = client.post("/archive/ask", json={"question": "x" * 1001})
    assert response.status_code == 422


def test_endpoint_returns_answer_with_citations(client, db_session, monkeypatch):
    sermon_id = _seed_ready_sermon(
        db_session,
        "The disciples were afraid in the storm on the sea. " * 100,
    )
    _index_sermon(db_session, db_session.get(Sermon, sermon_id))

    class FakeChat:
        provider_name = "fake"
        model_name = "fake-chat"

        async def complete(self, system, user):
            return '{"answer": "Jesus calmed the storm [1]."}'

    monkeypatch.setattr(
        archive_qa, "build_answer_provider", lambda: FakeChat()
    )

    response = client.post(
        "/archive/ask", json={"question": "storm disciples afraid"}
    )
    assert response.status_code == 200
    body = response.json()
    assert "[1]" in body["answer"]
    assert body["retrieved"] >= 1
    citation = body["citations"][0]
    assert citation["sermonId"] == str(sermon_id)
    assert citation["title"] == "The Calming of the Storm"
    assert citation["excerpt"]


def test_endpoint_503_without_llm_key(client, db_session, monkeypatch):
    _seed_ready_sermon(
        db_session,
        "The disciples were afraid in the storm on the sea. " * 100,
    )
    _index_sermon(db_session, db_session.query(Sermon).first())
    monkeypatch.setenv("LLM_API_KEY", "")
    from app.config import get_settings

    get_settings.cache_clear()
    try:
        response = client.post("/archive/ask", json={"question": "storm"})
        assert response.status_code == 503
        assert "LLM" in response.json()["detail"]
    finally:
        get_settings.cache_clear()
