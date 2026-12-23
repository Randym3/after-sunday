"""Tests for the archive Q&A service and the streaming POST /archive/ask endpoint."""
import asyncio
import json
import uuid

import pytest
from fastapi.testclient import TestClient

from app.auth import get_current_user_uuid
from app.db import get_db
from app.main import app
from app.models.sermon import Sermon
from app.services import archive_qa
from app.services.archive_qa import (
    build_answer_prompt,
    retrieval_query,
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


class ScriptedProvider:
    """Streams pre-set replies; an Exception in the script is raised instead."""

    provider_name = "fake"
    model_name = "fake-model"

    def __init__(self, *replies):
        self.replies = list(replies)
        self.prompts: list[str] = []

    async def stream(self, system, user):
        self.prompts.append(user)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        for word in reply.split(" "):
            yield word if word == reply.split(" ")[-1] else word + " "


def _collect(hits, provider, monkeypatch, question="fear?", history=None):
    monkeypatch.setattr(archive_qa, "build_answer_provider", lambda: provider)

    async def run():
        return [
            event
            async for event in archive_qa.stream_answer(
                question=question, hits=hits, history=history
            )
        ]

    return asyncio.run(run())


def _answer(events) -> str:
    return "".join(e["text"] for e in events if e["type"] == "delta")


# ---------------------------------------------------------------------------
# Prompt + retrieval query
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


def test_build_answer_prompt_includes_conversation_history_without_old_markers():
    prompt = build_answer_prompt(
        question="What about that teaching?",
        hits=[_hit(1)],
        history=[
            {"role": "user", "content": "What did the sermon say about fear?"},
            {"role": "assistant", "content": "It encouraged trust [1]."},
        ],
    )
    assert "user: What did the sermon say about fear?" in prompt["user"]
    assert "assistant: It encouraged trust." in prompt["user"]


def test_system_prompt_forbids_invention_and_requires_citations():
    assert "ONLY the numbered sermon excerpts" in archive_qa.SYSTEM_PROMPT
    assert "never invent" in archive_qa.SYSTEM_PROMPT


def test_retrieval_query_adds_the_previous_question_for_follow_ups():
    history = [
        {"role": "user", "content": "What did we hear about fear?"},
        {"role": "assistant", "content": "Trust God [1]."},
    ]
    assert retrieval_query("And prayer?", history) == "What did we hear about fear?\nAnd prayer?"
    assert retrieval_query("fear?", None) == "fear?"


# ---------------------------------------------------------------------------
# Retrieval
# ---------------------------------------------------------------------------


def test_retrieve_hits_caps_each_sermon_at_two_excerpts(db_session, monkeypatch):
    repeated = [_hit(i) for i in range(1, 6)]
    shared_id = uuid.uuid4()
    for hit in repeated:
        hit.sermon_id = shared_id
    others = [_hit(i) for i in range(6, 9)]

    async def fake_search(db, **kwargs):
        return repeated + others

    monkeypatch.setattr(archive_qa, "search_archive", fake_search)
    hits = asyncio.run(archive_qa.retrieve_hits(db_session, question="fear?"))
    assert [h.content for h in hits] == [
        "Excerpt 1 about the storm.",
        "Excerpt 2 about the storm.",
        "Excerpt 6 about the storm.",
        "Excerpt 7 about the storm.",
        "Excerpt 8 about the storm.",
    ]


def test_retrieve_hits_makes_no_llm_call_for_follow_ups(db_session, monkeypatch):
    queries: list[str] = []

    async def fake_search(db, **kwargs):
        queries.append(kwargs["query"])
        return [_hit(1)]

    def no_provider():
        raise AssertionError("retrieval must not call the chat model")

    monkeypatch.setattr(archive_qa, "search_archive", fake_search)
    monkeypatch.setattr(archive_qa, "build_answer_provider", no_provider)
    asyncio.run(
        archive_qa.retrieve_hits(
            db_session,
            question="And prayer?",
            history=[{"role": "user", "content": "fear?"}],
        )
    )
    assert queries == ["fear?\nAnd prayer?"]


# ---------------------------------------------------------------------------
# Streaming answer
# ---------------------------------------------------------------------------


def test_stream_sends_sources_first_then_text_then_done(monkeypatch):
    hit1, hit2 = _hit(1), _hit(2)
    events = _collect([hit1, hit2], ScriptedProvider("He said be calm [1]. Also [7]."), monkeypatch)

    assert events[0]["type"] == "sources"
    assert events[0]["retrieved"] == 2
    assert [s["excerpt"] for s in events[0]["sources"]] == [hit1.content, hit2.content]
    assert sum(e["type"] == "delta" for e in events) > 1
    assert _answer(events) == "He said be calm [1]. Also [7]."
    assert events[-1] == {"type": "done", "aiProvider": "fake", "aiModel": "fake-model"}


def test_stream_answers_without_the_model_when_nothing_matches(monkeypatch):
    provider = ScriptedProvider()
    events = _collect([], provider, monkeypatch)
    assert provider.prompts == []
    assert events[0] == {"type": "sources", "retrieved": 0, "sources": []}
    assert _answer(events) == archive_qa.NO_HITS_ANSWER
    assert events[-1]["type"] == "done"


def test_stream_retries_once_when_the_first_attempt_fails_before_any_text(monkeypatch):
    provider = ScriptedProvider(RuntimeError("429"), "Flee temptation [1].")
    events = _collect([_hit(1)], provider, monkeypatch)
    assert _answer(events) == "Flee temptation [1]."
    assert events[-1]["type"] == "done"


def test_stream_reports_an_error_after_two_failures(monkeypatch):
    provider = ScriptedProvider("", RuntimeError("down"))
    events = _collect([_hit(1)], provider, monkeypatch)
    assert events[-1]["type"] == "error"


def test_stream_does_not_retry_once_text_has_been_sent(monkeypatch):
    class DiesMidway:
        provider_name = "fake"
        model_name = "fake-model"
        calls = 0

        async def stream(self, system, user):
            DiesMidway.calls += 1
            yield "Half an answer"
            raise RuntimeError("connection reset")

    events = _collect([_hit(1)], DiesMidway(), monkeypatch)
    assert DiesMidway.calls == 1
    assert _answer(events) == "Half an answer"
    assert events[-1]["type"] == "error"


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


@pytest.fixture
def llm_key(monkeypatch):
    from app.config import get_settings

    monkeypatch.setenv("LLM_API_KEY", "test-key")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_endpoint_requires_auth():
    with TestClient(app) as c:
        response = c.post("/archive/ask", json={"question": "fear?"})
    assert response.status_code in (401, 403)


@pytest.mark.parametrize(
    "body",
    [
        {"question": "   "},
        {"question": "x" * 1001},
        {"question": "fear?", "history": [{"role": "system", "content": "No."}]},
        {"question": "fear?", "history": [{"role": "user", "content": "A turn."}] * 11},
        {"question": "fear?", "history": [{"role": "user", "content": "x" * 4001}]},
    ],
)
def test_endpoint_rejects_invalid_requests(client, body):
    assert client.post("/archive/ask", json=body).status_code == 422


def test_endpoint_streams_ndjson_events(client, monkeypatch, llm_key):
    hit = _hit(1)

    async def fake_search(db, **kwargs):
        return [hit]

    monkeypatch.setattr(archive_qa, "search_archive", fake_search)
    monkeypatch.setattr(
        archive_qa, "build_answer_provider", lambda: ScriptedProvider("Jesus calmed the storm [1].")
    )

    response = client.post("/archive/ask", json={"question": "storm"})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/x-ndjson")
    events = [json.loads(line) for line in response.text.splitlines() if line]
    assert events[0]["type"] == "sources"
    assert _answer(events) == "Jesus calmed the storm [1]."
    assert events[0]["sources"][0]["title"] == "The Calming of the Storm"


def test_endpoint_502_when_retrieval_fails(client, monkeypatch, llm_key):
    async def broken_search(db, **kwargs):
        raise RuntimeError("db down")

    monkeypatch.setattr(archive_qa, "search_archive", broken_search)
    assert client.post("/archive/ask", json={"question": "storm"}).status_code == 502


def test_endpoint_503_without_llm_key(client, monkeypatch):
    from app.config import get_settings

    monkeypatch.setenv("LLM_API_KEY", "")
    get_settings.cache_clear()
    try:
        response = client.post("/archive/ask", json={"question": "storm"})
        assert response.status_code == 503
        assert "LLM" in response.json()["detail"]
    finally:
        get_settings.cache_clear()


def test_endpoint_searches_a_real_indexed_sermon(client, db_session, monkeypatch, llm_key):
    from app.services.embeddings import MockEmbeddingProvider
    from app.services import sermon_index

    sermon = Sermon(
        created_by_user_id=uuid.uuid4(),
        title="The Calming of the Storm",
        source_type="transcript",
        transcript_status="ready",
        transcript="The disciples were afraid in the storm on the sea. " * 100,
    )
    db_session.add(sermon)
    db_session.commit()
    monkeypatch.setattr(
        sermon_index, "build_embedding_provider", lambda: MockEmbeddingProvider(delay_seconds=0.0)
    )
    asyncio.run(sermon_index.index_sermon(db_session, sermon))
    monkeypatch.setattr(
        archive_qa, "build_answer_provider", lambda: ScriptedProvider("They feared [1].")
    )

    response = client.post("/archive/ask", json={"question": "disciples afraid storm"})
    events = [json.loads(line) for line in response.text.splitlines() if line]
    assert events[0]["retrieved"] >= 1
    assert events[0]["sources"][0]["sermonId"] == str(sermon.id)
