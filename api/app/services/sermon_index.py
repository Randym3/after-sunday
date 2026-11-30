"""Sermon archive indexing: chunking, embedding, and hybrid retrieval.

Transcripts are split into paragraph-based chunks, embedded through the
configurable embedding provider, and stored in the ``sermon_chunks`` table.
Retrieval merges a vector-similarity leg with a keyword leg by reciprocal
rank fusion. On Postgres both legs run (pgvector + full-text search); on
SQLite (unit tests) the Postgres-only legs degrade gracefully and keyword
matching keeps dev flows testable.
"""

from __future__ import annotations

import asyncio
import re
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timezone

import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.models.sermon import Sermon
from app.models.sermon_chunk import SermonChunk
from app.services.embeddings import EmbeddingProvider, build_embedding_provider

# Chunk sizing (chars). A chunk is a run of whole paragraphs; paragraphs
# longer than HARD_MAX_CHARS are split by sentence.
TARGET_CHUNK_CHARS = 1200
HARD_MAX_CHARS = 1600
MIN_CHUNK_CHARS = 200

# Reciprocal rank fusion constant (standard value from the RRF paper).
RRF_K = 60

_EMBED_BATCH_SIZE = 64
_WORD_RE = re.compile(r"\w+")
_SENTENCE_RE = re.compile(r"[^.!?]*[.!?]+[\"')\]]*")


@dataclass
class Chunk:
    chunk_index: int
    content: str
    char_start: int
    char_end: int


@dataclass
class SearchHit:
    sermon_id: uuid.UUID
    chunk_index: int
    title: str | None
    preacher: str | None
    preached_at: date | None
    scripture_reference: str | None
    content: str
    char_start: int
    char_end: int
    score: float


# ---------------------------------------------------------------------------
# Chunking (pure functions — fully unit-testable)
# ---------------------------------------------------------------------------


def _paragraph_spans(transcript: str) -> list[tuple[int, int]]:
    """Absolute (start, end) spans of non-empty paragraphs."""
    spans: list[tuple[int, int]] = []
    pos = 0
    for raw in transcript.split("\n\n"):
        begin = pos
        pos += len(raw) + 2  # split consumed the "\n\n" separator
        if not raw.strip():
            continue
        lpad = len(raw) - len(raw.lstrip())
        rpad = len(raw) - len(raw.rstrip())
        spans.append((begin + lpad, begin + len(raw) - rpad))
    return spans


def _sentence_units(
    para_start: int, para_text: str
) -> list[tuple[int, int]]:
    """Absolute spans of sentences within one paragraph."""
    units: list[tuple[int, int]] = []
    last_end = 0
    for match in _SENTENCE_RE.finditer(para_text):
        text = match.group(0)
        stripped = text.strip()
        if not stripped:
            continue
        start = match.start() + (len(text) - len(text.lstrip()))
        end = match.start() + len(text) - (len(text) - len(text.rstrip()))
        units.append((para_start + start, para_start + end))
        last_end = match.end()
    if last_end < len(para_text):
        tail = para_text[last_end:].strip()
        if tail:
            trim = len(para_text[last_end:]) - len(para_text[last_end:].lstrip())
            units.append((para_start + last_end + trim, para_start + len(para_text)))
    return units


def _atomic_units(transcript: str) -> list[tuple[int, int]]:
    """Units no larger than HARD_MAX_CHARS: whole paragraphs, or sentence
    groups carved out of oversized paragraphs."""
    units: list[tuple[int, int]] = []
    for start, end in _paragraph_spans(transcript):
        length = end - start
        if length <= HARD_MAX_CHARS:
            units.append((start, end))
            continue
        # Oversized paragraph: group its sentences into pieces <= HARD_MAX.
        pieces: list[tuple[int, int]] = []
        piece_start: int | None = None
        piece_end = 0
        for s_start, s_end in _sentence_units(start, transcript[start:end]):
            if piece_start is None:
                piece_start, piece_end = s_start, s_end
                continue
            if (s_end - piece_start) > HARD_MAX_CHARS:
                pieces.append((piece_start, piece_end))
                piece_start, piece_end = s_start, s_end
            else:
                piece_end = s_end
        if piece_start is not None:
            pieces.append((piece_start, piece_end))
        if pieces:
            units.extend(pieces)
        else:
            # No sentence punctuation at all: cut at whitespace near the cap.
            cursor = start
            while cursor < end:
                cut = min(cursor + HARD_MAX_CHARS, end)
                if cut < end:
                    space = transcript.rfind(" ", cursor, cut)
                    if space > cursor:
                        cut = space
                units.append((cursor, cut))
                cursor = cut
    return units


def chunk_transcript(transcript: str) -> list[Chunk]:
    """Split a transcript into overlapping, offset-anchored chunks.

    Chunks are exact slices of the original transcript:
    ``transcript[char_start:char_end] == content`` for every chunk.
    Consecutive chunks share one-paragraph overlap (dropped only when the
    overlap would push a chunk past the hard cap).
    """
    units = _atomic_units(transcript)
    if not units:
        return []

    chunks: list[Chunk] = []

    def flush(start: int, end: int, index: int) -> None:
        chunks.append(
            Chunk(
                chunk_index=index,
                content=transcript[start:end],
                char_start=start,
                char_end=end,
            )
        )

    current: list[tuple[int, int]] = []
    current_len = 0

    def unit_length(unit: tuple[int, int]) -> int:
        return unit[1] - unit[0]

    for unit in units:
        if current:
            new_len = current_len + unit_length(unit)
            must_flush = new_len > HARD_MAX_CHARS or (
                new_len > TARGET_CHUNK_CHARS and current_len >= MIN_CHUNK_CHARS
            )
            if must_flush:
                flushed_start, flushed_end = current[0][0], current[-1][1]
                flush(flushed_start, flushed_end, len(chunks))
                overlap = current[-1]
                # Seed the next chunk with one-paragraph overlap, but only
                # if the overlap plus the incoming unit stays under the cap.
                if unit_length(overlap) + unit_length(unit) <= HARD_MAX_CHARS:
                    current = [overlap]
                    current_len = unit_length(overlap)
                else:
                    current = []
                    current_len = 0
        current.append(unit)
        current_len += unit_length(unit)

    if current:
        flush(current[0][0], current[-1][1], len(chunks))

    return chunks


# ---------------------------------------------------------------------------
# Staleness / dirty detection
# ---------------------------------------------------------------------------


def is_index_stale(sermon: Sermon, model_name: str) -> bool:
    """True when the sermon's chunks must be (re-)embedded.

    The inline hooks clear ``transcript_embedded_at`` whenever the
    transcript changes, so a missing stamp or a different model means
    stale. The backfill sweep converges even if an inline re-embed failed.
    """
    if sermon.transcript_embedded_at is None:
        return True
    return sermon.transcript_embedded_model != model_name


# ---------------------------------------------------------------------------
# Index update
# ---------------------------------------------------------------------------


async def _embed_batched(
    provider: EmbeddingProvider, texts: list[str], batch_size: int = _EMBED_BATCH_SIZE
) -> list[list[float]]:
    vectors: list[list[float]] = []
    for i in range(0, len(texts), batch_size):
        vectors.extend(await provider.embed(texts[i : i + batch_size]))
    return vectors


async def index_sermon(
    db: Session,
    sermon: Sermon,
    *,
    force: bool = False,
    provider: EmbeddingProvider | None = None,
) -> str:
    """(Re-)embed one sermon's transcript. Returns ``indexed | skipped | failed``.

    Never raises into the caller: on provider failure the dirty columns are
    left untouched so the backfill sweep retries later.
    """
    transcript = sermon.transcript or ""
    if not transcript.strip():
        return "skipped"
    if sermon.transcript_status != "ready" and not force:
        return "skipped"

    provider = provider or build_embedding_provider()
    if not force and not is_index_stale(sermon, provider.model_name):
        return "skipped"

    chunks = chunk_transcript(transcript)
    if not chunks:
        return "skipped"

    try:
        vectors = await _embed_batched(provider, [c.content for c in chunks])
    except Exception as exc:
        print(
            f"[archive] Embedding failed for sermon {sermon.id}: "
            f"sweep will retry ({type(exc).__name__})"
        )
        return "failed"

    db.query(SermonChunk).filter(SermonChunk.sermon_id == sermon.id).delete()
    for chunk, vector in zip(chunks, vectors):
        db.add(
            SermonChunk(
                sermon_id=sermon.id,
                chunk_index=chunk.chunk_index,
                content=chunk.content,
                char_start=chunk.char_start,
                char_end=chunk.char_end,
                embedding_model=provider.model_name,
                embedding=vector,
            )
        )
    sermon.transcript_embedded_at = datetime.now(timezone.utc)
    sermon.transcript_embedded_model = provider.model_name
    db.commit()
    return "indexed"


# ---------------------------------------------------------------------------
# Hybrid retrieval
# ---------------------------------------------------------------------------


def _vector_leg(
    db: Session, query_vector: list[float], candidate_limit: int
) -> list[tuple[uuid.UUID, int]]:
    """Chunks nearest to the query vector (Postgres/pgvector only)."""
    try:
        rows = (
            db.query(SermonChunk.sermon_id, SermonChunk.chunk_index)
            .order_by(SermonChunk.embedding.cosine_distance(query_vector))
            .limit(candidate_limit)
            .all()
        )
    except Exception:
        # SQLite (tests) has no vector math; degrade to keyword-only.
        return []
    return [(row[0], row[1]) for row in rows]


def _keyword_leg(
    db: Session, query: str, candidate_limit: int
) -> list[tuple[uuid.UUID, int]]:
    """Keyword matches: Postgres full-text search, LIKE fallback elsewhere."""
    try:
        tsv = func.to_tsvector("english", SermonChunk.content)
        tsq = func.websearch_to_tsquery("english", query)
        rows = (
            db.query(SermonChunk.sermon_id, SermonChunk.chunk_index)
            .filter(tsv.op("@@")(tsq))
            .order_by(sa.desc(func.ts_rank(tsv, tsq)))
            .limit(candidate_limit)
            .all()
        )
        return [(row[0], row[1]) for row in rows]
    except Exception:
        pass

    terms = [t for t in _WORD_RE.findall(query.lower()) if t]
    if not terms:
        return []
    conditions = [SermonChunk.content.ilike(f"%{term}%") for term in terms]
    rows = db.query(SermonChunk).filter(sa.and_(*conditions)).all()
    scored: list[tuple[int, uuid.UUID, int]] = []
    for chunk in rows:
        lowered = chunk.content.lower()
        term_count = sum(1 for term in terms if term in lowered)
        scored.append((-term_count, chunk.sermon_id, chunk.chunk_index))
    scored.sort()
    return [(key[1], key[2]) for key in scored[:candidate_limit]]


def _rrf_merge(
    legs: list[list[tuple[uuid.UUID, int]]], limit: int
) -> list[tuple[uuid.UUID, int, float]]:
    scores: dict[tuple[uuid.UUID, int], float] = {}
    for leg in legs:
        for rank, key in enumerate(leg, start=1):
            scores[key] = scores.get(key, 0.0) + 1.0 / (RRF_K + rank)
    ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    return [(key[0], key[1], score) for key, score in ranked[:limit]]


async def search_archive(
    db: Session, *, query: str, limit: int = 8
) -> list[SearchHit]:
    """Hybrid archive search: vector similarity + keyword match, merged by
    reciprocal rank fusion."""
    query = query.strip()
    if not query:
        return []

    try:
        query_vector = (await build_embedding_provider().embed([query]))[0]
        vector_hits = _vector_leg(db, query_vector, candidate_limit=25)
    except Exception as exc:
        # Provider down or out of quota: answer from keyword matches instead of failing the question.
        print(f"[archive] Query embedding failed, keyword search only ({type(exc).__name__})")
        vector_hits = []
    keyword_hits = _keyword_leg(db, query, candidate_limit=25)
    merged = _rrf_merge([vector_hits, keyword_hits], limit=limit)
    if not merged:
        return []

    rows = (
        db.query(SermonChunk, Sermon)
        .join(Sermon, SermonChunk.sermon_id == Sermon.id)
        .filter(
            sa.tuple_(SermonChunk.sermon_id, SermonChunk.chunk_index).in_(
                [(sermon_id, chunk_index) for sermon_id, chunk_index, _ in merged]
            )
        )
        .all()
    )
    by_key = {(chunk.sermon_id, chunk.chunk_index): (chunk, sermon) for chunk, sermon in rows}

    hits: list[SearchHit] = []
    for sermon_id, chunk_index, score in merged:
        found = by_key.get((sermon_id, chunk_index))
        if found is None:
            continue
        chunk, sermon = found
        hits.append(
            SearchHit(
                sermon_id=sermon.id,
                chunk_index=chunk.chunk_index,
                title=sermon.title,
                preacher=sermon.preacher,
                preached_at=sermon.preached_at,
                scripture_reference=sermon.scripture_reference,
                content=chunk.content,
                char_start=chunk.char_start,
                char_end=chunk.char_end,
                score=score,
            )
        )
    return hits
