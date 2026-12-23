"""Archive Q&A: grounded answer DRAFTS from retrieved sermon excerpts.

The answer streams back as events so the page can show sources right after
retrieval and then the answer as it is written:

    {"type": "sources", "retrieved": n, "sources": [...]}
    {"type": "delta", "text": "..."}            (many)
    {"type": "done", "aiProvider": ..., "aiModel": ...}

Inline [n] markers point at sources[n-1]; the page resolves them itself.
    {"type": "error", "message": "..."}

Answers are drafts for staff review; nothing is ever auto-sent.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from typing import AsyncIterator, Mapping, Protocol

from sqlalchemy.orm import Session

from app.config import get_settings
from app.services.sermon_index import SearchHit, search_archive

SYSTEM_PROMPT = (
    "You are a research assistant for a church's staff. Answer the question "
    "using ONLY the numbered sermon excerpts provided. Cite excerpts inline "
    "as [1], [2]. If the excerpts don't contain the answer, say so plainly "
    "and never invent quotes, scripture, or events. Write in a warm, pastoral "
    "tone, in short paragraphs of plain text (no markdown headings). For "
    "questions about what the church teaches or believes, synthesize across "
    "the sermons and mention the preacher and date where helpful."
)

NO_HITS_ANSWER = (
    "I couldn't find anything in the sermon archive about that yet. "
    "Try different wording, or check back as more sermons are indexed."
)

_MARKER_RE = re.compile(r"\s*\[\d+\]")

HistoryTurn = Mapping[str, str]


def _format_history(history: list[HistoryTurn]) -> str:
    # Old [n] markers point at earlier turns' excerpts; drop them so they can't be confused with this turn's.
    return "\n".join(
        f"{turn['role']}: {_MARKER_RE.sub('', turn['content'])}" for turn in history[-6:]
    )


def retrieval_query(question: str, history: list[HistoryTurn] | None) -> str:
    """Search text for this turn.

    A follow-up like "what about prayer?" only makes sense next to the
    previous question, so the last user turn is prepended. This replaces a
    separate LLM "rewrite the question" call, which added a full model
    round trip before retrieval could even start.
    """
    previous = next(
        (turn["content"] for turn in reversed(history or []) if turn["role"] == "user"),
        None,
    )
    return f"{previous}\n{question}" if previous else question


def build_answer_prompt(
    *, question: str, hits: list[SearchHit], history: list[HistoryTurn] | None = None
) -> dict:
    """Build the exact system + user messages sent to the chat LLM."""
    excerpts: list[str] = []
    for i, hit in enumerate(hits, start=1):
        header_parts = [f'"{hit.title}"' if hit.title else "(untitled)"]
        if hit.preacher:
            header_parts.append(hit.preacher)
        if hit.preached_at is not None:
            header_parts.append(hit.preached_at.strftime("%B %-d, %Y"))
        if hit.scripture_reference:
            header_parts.append(hit.scripture_reference)
        excerpts.append(f"[{i}] {' | '.join(header_parts)}\n{hit.content}")

    conversation = (
        f"Conversation so far:\n{_format_history(history)}\n\n" if history else ""
    )
    return {
        "system": SYSTEM_PROMPT,
        "user": (
            f"{conversation}Question: {question}\n\n"
            "Sermon excerpts:\n\n" + "\n\n".join(excerpts) + "\n\n"
            "Answer the question using only these excerpts, citing them "
            "inline as [1], [2], and so on."
        ),
    }


class AnswerProvider(Protocol):
    provider_name: str
    model_name: str

    def stream(self, system: str, user: str) -> AsyncIterator[str]: ...


@lru_cache(maxsize=4)
def _chat_client(api_key: str, base_url: str):
    # One client per config keeps the HTTP connection pool warm between questions.
    from openai import AsyncOpenAI

    return AsyncOpenAI(api_key=api_key, base_url=base_url)


class ChatAnswerProvider:
    """Streams answers from any OpenAI-compatible chat endpoint."""

    provider_name = "openai_compatible"

    def __init__(self, api_key: str, base_url: str, model: str) -> None:
        self._client = _chat_client(api_key, base_url)
        self.model_name = model

    async def stream(self, system: str, user: str) -> AsyncIterator[str]:
        response = await self._client.chat.completions.create(
            model=self.model_name,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=0.2,
            stream=True,
        )
        async for chunk in response:
            if chunk.choices and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content


class MockAnswerProvider:
    """Deterministic offline answer (dev only)."""

    provider_name = "mock"
    model_name = "mock-chat"

    async def stream(self, system: str, user: str) -> AsyncIterator[str]:
        header = next(
            (line[4:] for line in user.splitlines() if line.startswith("[1] ")), ""
        )
        text = f"This is a mock answer (dev only), grounded in the first excerpt: {header} [1]."
        for word in text.split(" "):
            yield word + " "


def build_answer_provider() -> AnswerProvider:
    """Real chat provider when an LLM key is set, else mock (dev only)."""
    settings = get_settings()
    if settings.llm_api_key:
        return ChatAnswerProvider(
            api_key=settings.llm_api_key,
            base_url=settings.llm_base_url,
            model=settings.llm_model,
        )
    return MockAnswerProvider()


@dataclass
class ArchiveCitation:
    sermon_id: uuid.UUID
    chunk_index: int
    title: str | None
    preacher: str | None
    preached_at: date | None
    scripture_reference: str | None
    excerpt: str
    score: float

    @classmethod
    def from_hit(cls, hit: SearchHit) -> "ArchiveCitation":
        return cls(
            sermon_id=hit.sermon_id,
            chunk_index=hit.chunk_index,
            title=hit.title,
            preacher=hit.preacher,
            preached_at=hit.preached_at,
            scripture_reference=hit.scripture_reference,
            excerpt=hit.content,
            score=hit.score,
        )

    def to_json(self) -> dict:
        return {
            "sermonId": str(self.sermon_id),
            "chunkIndex": self.chunk_index,
            "title": self.title,
            "preacher": self.preacher,
            "preachedAt": self.preached_at.isoformat() if self.preached_at else None,
            "scriptureReference": self.scripture_reference,
            "excerpt": self.excerpt,
            "score": self.score,
        }


async def retrieve_hits(
    db: Session,
    *,
    question: str,
    history: list[HistoryTurn] | None = None,
    limit: int = 8,
) -> list[SearchHit]:
    """Hybrid search for this turn, at most two excerpts per sermon."""
    raw_hits = await search_archive(
        db, query=retrieval_query(question, history), limit=24
    )
    return _cap_hits_per_sermon(raw_hits, limit=limit)


async def stream_answer(
    *,
    question: str,
    hits: list[SearchHit],
    history: list[HistoryTurn] | None = None,
) -> AsyncIterator[dict]:
    """Stream a grounded answer draft for already-retrieved excerpts.

    Takes hits instead of a DB session so nothing touches the database once
    the response has started streaming.
    """
    yield {
        "type": "sources",
        "retrieved": len(hits),
        "sources": [ArchiveCitation.from_hit(hit).to_json() for hit in hits],
    }
    if not hits:
        yield {"type": "delta", "text": NO_HITS_ANSWER}
        yield {"type": "done", "aiProvider": None, "aiModel": None}
        return

    provider = build_answer_provider()
    prompt = build_answer_prompt(question=question, hits=hits, history=history)
    answer = ""
    # One retry, but only before the first token: once text is on screen a retry would duplicate it.
    for attempt in range(2):
        try:
            async for text in provider.stream(prompt["system"], prompt["user"]):
                answer += text
                yield {"type": "delta", "text": text}
            if not answer.strip():
                raise RuntimeError("LLM returned an empty response")
            break
        except Exception as exc:
            print(f"[archive] Answer attempt {attempt + 1} failed: {type(exc).__name__}: {str(exc)[:200]}")
            if answer.strip() or attempt == 1:
                yield {"type": "error", "message": "The answer couldn't be finished. Please try again."}
                return

    yield {
        "type": "done",
        "aiProvider": provider.provider_name,
        "aiModel": provider.model_name,
    }


def _cap_hits_per_sermon(hits: list[SearchHit], *, limit: int) -> list[SearchHit]:
    """Keep retrieval order while limiting each sermon to two excerpts."""
    counts: dict[object, int] = {}
    selected: list[SearchHit] = []
    for hit in hits:
        count = counts.get(hit.sermon_id, 0)
        if count >= 2:
            continue
        selected.append(hit)
        counts[hit.sermon_id] = count + 1
        if len(selected) >= limit:
            break
    return selected
