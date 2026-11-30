"""Archive Q&A: grounded answer DRAFTS from retrieved sermon excerpts.

Uses the existing chat LLM config (LLM_* — the same provider as follow-up
generation) with no new dependencies. The LLM answers only from numbered
excerpts and cites them inline; citations that don't resolve to a retrieved
excerpt are filtered out. Answers are drafts for staff review — nothing is
ever auto-sent (product rule #1).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Mapping, Protocol

from sqlalchemy.orm import Session

from app.config import get_settings
from app.services.follow_up import _parse_json_object
from app.services.sermon_index import SearchHit, search_archive

SYSTEM_PROMPT = (
    "You are a research assistant for a church's staff. Answer the question "
    "using ONLY the numbered sermon excerpts provided. Cite excerpts inline "
    "as [1], [2]. If the excerpts don't contain the answer, say so plainly "
    "— never invent quotes, scripture, or events. Write in a warm, pastoral "
    "tone. For questions about what the church teaches or believes, synthesize "
    "across the sermons and mention the preacher and date where helpful. "
    "Respond only with JSON: {\"answer\": str}."
)

NO_HITS_ANSWER = (
    "I couldn't find anything in the sermon archive about that yet. "
    "Try different wording, or check back as more sermons are indexed."
)

# Mirrors the tolerant JSON parsing used by follow_up.py.
_CITATION_RE = re.compile(r"\[(\d+)\]")


HistoryTurn = Mapping[str, str] | tuple[str, str]


def _history_role_content(turn: HistoryTurn) -> tuple[str, str]:
    if isinstance(turn, Mapping):
        return turn["role"], turn["content"]
    return turn


def _format_history(history: list[HistoryTurn]) -> str:
    # Old [n] markers point at earlier turns' excerpts; drop them so they can't be confused with this turn's.
    return "\n".join(
        f"{role}: {re.sub(r'\s*\[\d+\]', '', content)}"
        for role, content in (_history_role_content(turn) for turn in history[-6:])
    )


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
        header = " — ".join(header_parts)
        excerpts.append(f"[{i}] {header}\n{hit.content}")

    numbered = "\n\n".join(excerpts)
    conversation = (
        f"Conversation so far:\n{_format_history(history)}\n\n"
        if history
        else ""
    )
    return {
        "system": SYSTEM_PROMPT,
        "user": (
            f"{conversation}Question: {question}\n\n"
            f"Sermon excerpts:\n\n{numbered}\n\n"
            f"Answer the question using only these excerpts, citing them "
            f"inline as [1], [2], and so on."
        ),
    }


def parse_answer(content: str) -> str:
    """Extract the answer string from the model's JSON response.

    Tolerates markdown fences or surrounding prose; raises RuntimeError on
    unparsable output (mapped to 502 by the endpoint).
    """
    try:
        data = _parse_json_object(content)
    except RuntimeError:
        data = _lenient_answer_object(content)
    answer = data.get("answer")
    if not isinstance(answer, str) or not answer.strip():
        raise RuntimeError("LLM response was missing an answer string")
    return answer.strip()


_ANSWER_FIELD_RE = re.compile(r'"answer"\s*:\s*"(.*)"\s*}?\s*(?:```)?\s*$', re.DOTALL)


def _lenient_answer_object(content: str) -> dict:
    """Rescue {"answer": "..."} replies with raw newlines or unescaped quotes inside the string."""
    import json

    start, end = content.find("{"), content.rfind("}")
    if 0 <= start < end:
        try:
            data = json.loads(content[start : end + 1], strict=False)
            if isinstance(data, dict):
                return data
        except ValueError:
            pass
    match = _ANSWER_FIELD_RE.search(content)
    if match:
        return {"answer": match.group(1).replace('\\"', '"').replace("\\n", "\n")}
    raise RuntimeError(f"LLM returned invalid JSON: {content[:200]!r}")


def extract_citation_numbers(text: str, valid: set[int]) -> list[int]:
    """Valid citation numbers in first-appearance order, deduped."""
    seen: list[int] = []
    for match in _CITATION_RE.finditer(text):
        number = int(match.group(1))
        if number in valid and number not in seen:
            seen.append(number)
    return seen


class AnswerProvider(Protocol):
    """Structural type for the chat provider used by ask_archive."""

    provider_name: str
    model_name: str

    async def complete(self, system: str, user: str) -> str: ...


class ChatAnswerProvider:
    """Answers questions via any OpenAI-compatible chat endpoint."""

    provider_name = "openai_compatible"

    def __init__(self, api_key: str, base_url: str, model: str) -> None:
        self._api_key = api_key
        self._base_url = base_url
        self.model_name = model

    async def complete(self, system: str, user: str) -> str:
        from openai import AsyncOpenAI

        client = AsyncOpenAI(api_key=self._api_key, base_url=self._base_url)
        response = await client.chat.completions.create(
            model=self.model_name,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=0.2,
        )
        content = response.choices[0].message.content
        if not content:
            raise RuntimeError("LLM returned an empty response")
        return content


class MockAnswerProvider:
    """Deterministic offline answer (dev only)."""

    provider_name = "mock"
    model_name = "mock-chat"

    async def complete(self, system: str, user: str) -> str:
        header = ""
        for line in user.splitlines():
            if line.startswith("[1] "):
                header = line[4:]
                break
        import json

        return json.dumps(
            {
                "answer": (
                    "This is a mock answer (dev only), grounded in the "
                    f"first retrieved excerpt: {header} [1]."
                )
            }
        )


def build_answer_provider() -> ChatAnswerProvider | MockAnswerProvider:
    """Real chat provider when an LLM key is set, else mock (dev only)."""
    settings = get_settings()
    if settings.llm_api_key:
        return ChatAnswerProvider(
            api_key=settings.llm_api_key,
            base_url=settings.llm_base_url,
            model=settings.llm_model,
        )
    print("[archive] No LLM_API_KEY set — using mock answer provider (dev only)")
    return MockAnswerProvider()


@dataclass
class ArchiveCitation:
    sermon_id: object
    chunk_index: int
    title: str | None
    preacher: str | None
    preached_at: object
    scripture_reference: str | None
    excerpt: str
    score: float


@dataclass
class ArchiveAnswer:
    answer: str
    citations: list[ArchiveCitation]
    retrieved: int
    ai_provider: str | None = None
    ai_model: str | None = None


async def ask_archive(
    db: Session,
    *,
    question: str,
    history: list[HistoryTurn] | None = None,
    limit: int = 8,
) -> ArchiveAnswer:
    """Retrieve excerpts and ask the chat LLM for a grounded answer draft."""
    provider = build_answer_provider() if history else None
    standalone_question = question
    if history and provider is not None:
        try:
            rewrite = await provider.complete(
                (
                    "Rewrite the latest question as a standalone archive search "
                    "query. Respond only with JSON: {\"query\": str}."
                ),
                (
                    f"Conversation so far:\n{_format_history(history)}\n\n"
                    f"Latest question: {question}"
                ),
            )
            data = _parse_json_object(rewrite)
            query = data.get("query")
            if isinstance(query, str) and query.strip():
                standalone_question = query.strip()
        except Exception:
            standalone_question = question

    raw_hits = await search_archive(db, query=standalone_question, limit=24)
    hits = _cap_hits_per_sermon(raw_hits, limit=limit)
    if not hits:
        return ArchiveAnswer(
            answer=NO_HITS_ANSWER, citations=[], retrieved=0
        )

    if provider is None:
        provider = build_answer_provider()
    prompt = build_answer_prompt(question=question, hits=hits, history=history)
    # One retry: the chat provider occasionally rate-limits, errors, or returns an empty/unreadable reply.
    for attempt in range(2):
        try:
            content = await provider.complete(prompt["system"], prompt["user"])
            answer_text = parse_answer(content)
            break
        except Exception as exc:
            print(f"[archive] Answer attempt {attempt + 1} failed: {type(exc).__name__}: {str(exc)[:200]}")
            if attempt == 1:
                raise

    valid = set(range(1, len(hits) + 1))
    cited_numbers = extract_citation_numbers(answer_text, valid)
    citations = [
        ArchiveCitation(
            sermon_id=hits[number - 1].sermon_id,
            chunk_index=hits[number - 1].chunk_index,
            title=hits[number - 1].title,
            preacher=hits[number - 1].preacher,
            preached_at=hits[number - 1].preached_at,
            scripture_reference=hits[number - 1].scripture_reference,
            excerpt=hits[number - 1].content,
            score=hits[number - 1].score,
        )
        for number in cited_numbers
    ]
    # Fall back to the top excerpts when the model cited nothing valid, so
    # the UI always shows where the answer plausibly came from.
    if not citations:
        citations = [
            ArchiveCitation(
                sermon_id=hit.sermon_id,
                chunk_index=hit.chunk_index,
                title=hit.title,
                preacher=hit.preacher,
                preached_at=hit.preached_at,
                scripture_reference=hit.scripture_reference,
                excerpt=hit.content,
                score=hit.score,
            )
            for hit in hits[:2]
        ]

    return ArchiveAnswer(
        answer=answer_text,
        citations=citations,
        retrieved=len(hits),
        ai_provider=provider.provider_name,
        ai_model=provider.model_name,
    )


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
