"""Tests for the sermon archive indexing service (SQLite + mock provider)."""
import asyncio
import uuid

import pytest

from app.models.sermon import Sermon
from app.models.sermon_chunk import SermonChunk
from app.services import sermon_index
from app.services.embeddings import MockEmbeddingProvider


def _make_sermon(**overrides) -> Sermon:
    defaults = dict(
        created_by_user_id=uuid.uuid4(),
        title="The Calming of the Storm",
        preacher="Randy Meneses",
        scripture_reference="Mark 4:35–41",
        source_type="transcript",
        transcript_status="ready",
        transcript=(
            "Peace be still. The disciples were afraid in the storm, and the "
            "wind and waves threatened to swallow the boat whole. " * 10
            + "\n\n"
            "Jesus trusted the Father completely. He slept on the boat while "
            "the waves crashed around him, resting in the care of His Father. "
            * 10
            + "\n\n"
            "Fear and faith cannot rule the same heart. When we fix our eyes "
            "on Jesus, the storm loses its power over us, and His peace "
            "guards our hearts. " * 10
        ),
    )
    defaults.update(overrides)
    return Sermon(**defaults)


# ---------------------------------------------------------------------------
# Chunking
# ---------------------------------------------------------------------------


def test_chunk_transcript_empty_and_whitespace():
    assert sermon_index.chunk_transcript("") == []
    assert sermon_index.chunk_transcript("   \n\n  \n") == []


def test_chunk_transcript_single_short_paragraph():
    chunks = sermon_index.chunk_transcript("Peace be still.")
    assert len(chunks) == 1
    assert chunks[0].content == "Peace be still."
    assert chunks[0].char_start == 0
    assert chunks[0].char_end == len("Peace be still.")


def test_chunk_transcript_offsets_point_into_original():
    para = (
        "Jesus trusted the Father completely even when the waves crashed "
        "around the boat and the disciples feared for their lives. "
    ) * 8  # ~1,050 chars each
    transcript = f"{para}\n\n{para}\n\n{para}"
    chunks = sermon_index.chunk_transcript(transcript)
    assert len(chunks) >= 2
    for chunk in chunks:
        assert transcript[chunk.char_start : chunk.char_end] == chunk.content


def test_chunk_transcript_indexes_are_ordered():
    para = "Paragraph about prayer and faithfulness in every season of life. " * 25
    transcript = "\n\n".join(para for _ in range(6))
    chunks = sermon_index.chunk_transcript(transcript)
    assert len(chunks) >= 2
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))


def test_chunk_transcript_splits_huge_paragraph():
    # One paragraph far beyond the target size must be split by sentences.
    huge = "This is a sentence about grace. " * 120  # ~3,800 chars
    chunks = sermon_index.chunk_transcript(huge)
    assert len(chunks) > 1
    for chunk in chunks:
        assert len(chunk.content) <= sermon_index.HARD_MAX_CHARS
    joined = " ".join(c.content for c in chunks)
    assert "grace." in joined  # no content lost


def test_chunk_transcript_unicode_survives():
    transcript = "Grâce et paix – " + "χοῖρος " * 30
    chunks = sermon_index.chunk_transcript(transcript)
    assert chunks
    for chunk in chunks:
        assert transcript[chunk.char_start : chunk.char_end] == chunk.content


# ---------------------------------------------------------------------------
# Staleness / dirty detection
# ---------------------------------------------------------------------------


def test_is_index_stale_when_never_embedded(db_session):
    sermon = _make_sermon()
    db_session.add(sermon)
    db_session.commit()
    assert sermon_index.is_index_stale(sermon, "mock-embeddings") is True


def test_is_index_stale_when_model_changed(db_session):
    sermon = _make_sermon(
        transcript_embedded_model="old-model",
    )
    from datetime import datetime, timezone

    sermon.transcript_embedded_at = datetime.now(timezone.utc)
    db_session.add(sermon)
    db_session.commit()
    assert sermon_index.is_index_stale(sermon, "mock-embeddings") is True


def test_is_index_fresh_when_embedded_with_same_model(db_session):
    from datetime import datetime, timezone

    sermon = _make_sermon(
        transcript_embedded_model="mock-embeddings",
        transcript_embedded_at=datetime.now(timezone.utc),
    )
    db_session.add(sermon)
    db_session.commit()
    assert sermon_index.is_index_stale(sermon, "mock-embeddings") is False


# ---------------------------------------------------------------------------
# index_sermon
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_provider(monkeypatch):
    provider = MockEmbeddingProvider(delay_seconds=0.0)
    monkeypatch.setattr(sermon_index, "build_embedding_provider", lambda: provider)
    return provider


def test_index_sermon_creates_chunks(db_session, mock_provider):
    sermon = _make_sermon()
    db_session.add(sermon)
    db_session.commit()

    status = asyncio.run(sermon_index.index_sermon(db_session, sermon))
    assert status == "indexed"
    chunks = (
        db_session.query(SermonChunk)
        .filter_by(sermon_id=sermon.id)
        .order_by(SermonChunk.chunk_index)
        .all()
    )
    assert len(chunks) >= 2
    assert all(c.embedding_model == "mock-embeddings" for c in chunks)
    assert sermon.transcript_embedded_model == "mock-embeddings"
    assert sermon.transcript_embedded_at is not None


def test_index_sermon_is_idempotent(db_session, mock_provider):
    sermon = _make_sermon()
    db_session.add(sermon)
    db_session.commit()

    asyncio.run(sermon_index.index_sermon(db_session, sermon))
    first = (
        db_session.query(SermonChunk).filter_by(sermon_id=sermon.id).all()
    )
    assert first
    stamp = sermon.transcript_embedded_at

    status = asyncio.run(sermon_index.index_sermon(db_session, sermon))
    assert status == "skipped"
    again = (
        db_session.query(SermonChunk).filter_by(sermon_id=sermon.id).all()
    )
    assert {(c.chunk_index, c.content) for c in again} == {
        (c.chunk_index, c.content) for c in first
    }
    assert sermon.transcript_embedded_at == stamp


def test_index_sermon_reindexes_after_edit(db_session, mock_provider):
    sermon = _make_sermon()
    db_session.add(sermon)
    db_session.commit()
    asyncio.run(sermon_index.index_sermon(db_session, sermon))

    # Staff edits the transcript: embedded stamp cleared, re-index converges.
    sermon.transcript = sermon.transcript + "\n\nA closing prayer."
    sermon.transcript_embedded_at = None
    db_session.commit()

    status = asyncio.run(sermon_index.index_sermon(db_session, sermon))
    assert status == "indexed"
    contents = [
        c.content
        for c in db_session.query(SermonChunk).filter_by(sermon_id=sermon.id)
    ]
    assert any("closing prayer" in c for c in contents)


def test_index_sermon_force_reembeds(db_session, mock_provider):
    sermon = _make_sermon()
    db_session.add(sermon)
    db_session.commit()
    asyncio.run(sermon_index.index_sermon(db_session, sermon))
    status = asyncio.run(
        sermon_index.index_sermon(db_session, sermon, force=True)
    )
    assert status == "indexed"


def test_index_sermon_skips_empty_transcript(db_session, mock_provider):
    sermon = _make_sermon(transcript=None, transcript_status="not_started")
    db_session.add(sermon)
    db_session.commit()
    status = asyncio.run(sermon_index.index_sermon(db_session, sermon))
    assert status == "skipped"
    assert db_session.query(SermonChunk).count() == 0


def test_index_sermon_failure_leaves_state_untouched(db_session, mock_provider):
    sermon = _make_sermon()
    db_session.add(sermon)
    db_session.commit()

    class ExplodingProvider(MockEmbeddingProvider):
        async def embed(self, texts):
            raise RuntimeError("provider down")

    exploding = ExplodingProvider(delay_seconds=0.0)
    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(
        sermon_index, "build_embedding_provider", lambda: exploding
    )
    try:
        status = asyncio.run(sermon_index.index_sermon(db_session, sermon))
    finally:
        monkeypatch.undo()
    assert status == "failed"
    assert db_session.query(SermonChunk).filter_by(sermon_id=sermon.id).count() == 0
    assert sermon.transcript_embedded_at is None
    assert sermon.transcript_embedded_model is None


# ---------------------------------------------------------------------------
# search_archive (SQLite: keyword + scoring path without vector math)
# ---------------------------------------------------------------------------


def test_search_archive_finds_keyword_matches(db_session, mock_provider):
    sermon = _make_sermon()
    db_session.add(sermon)
    db_session.commit()
    asyncio.run(sermon_index.index_sermon(db_session, sermon))

    hits = asyncio.run(
        sermon_index.search_archive(db_session, query="storm disciples afraid")
    )
    assert hits, "expected keyword hits on SQLite"
    assert hits[0].sermon_id == sermon.id
    assert hits[0].title == "The Calming of the Storm"
    assert hits[0].preacher == "Randy Meneses"
    assert hits[0].scripture_reference == "Mark 4:35–41"
    assert hits[0].score > 0


def test_search_archive_no_hits(db_session, mock_provider):
    sermon = _make_sermon()
    db_session.add(sermon)
    db_session.commit()
    asyncio.run(sermon_index.index_sermon(db_session, sermon))
    hits = asyncio.run(
        sermon_index.search_archive(db_session, query="zzzqqqxyzzy")
    )
    assert hits == []


def test_search_archive_respects_limit(db_session, mock_provider):
    transcript = "\n\n".join(
        f"Paragraph {i} about prayer and fasting. " + "word " * 50
        for i in range(10)
    )
    sermon = _make_sermon(transcript=transcript)
    db_session.add(sermon)
    db_session.commit()
    asyncio.run(sermon_index.index_sermon(db_session, sermon))
    hits = asyncio.run(
        sermon_index.search_archive(db_session, query="prayer fasting", limit=3)
    )
    assert 0 < len(hits) <= 3


def test_search_falls_back_to_keywords_when_query_embedding_fails(db_session, monkeypatch):
    """An embedding outage or quota error must not break archive questions."""

    class FailingProvider:
        async def embed(self, texts):
            raise RuntimeError("quota exceeded")

    monkeypatch.setattr(sermon_index, "build_embedding_provider", lambda: FailingProvider())
    seen = {}
    monkeypatch.setattr(
        sermon_index,
        "_keyword_leg",
        lambda db, query, candidate_limit: seen.setdefault("query", query) and [],
    )

    hits = asyncio.run(sermon_index.search_archive(db_session, query="forgiveness"))

    assert hits == []
    assert seen["query"] == "forgiveness"
