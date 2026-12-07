"""Classify a sermon's content type and tag its topics with one LLM call.

Runs whenever a transcript becomes ready (app/services/archive_hooks.py) and
in bulk via scripts/analyze_sermon_archive.py. The model reads the title and
a sample of the transcript, never the whole thing: a panel or devotional is
obvious from the title and opening minutes, and topics show across a
beginning/middle/end sample. Results are suggestions staff can edit.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.sermon import Sermon
from app.services.follow_up import _parse_json_object
from app.services.sermon_topics import CONTENT_TYPES, TOPICS

MAX_TOPICS = 6
_OPENING_CHARS = 6_000
_MIDDLE_CHARS = 3_000
_ENDING_CHARS = 3_000
_SAMPLE_CHARS = _OPENING_CHARS + _MIDDLE_CHARS + _ENDING_CHARS

SYSTEM_PROMPT = (
    "You classify recordings from a Reformed Baptist church's YouTube archive.\n"
    "Return ONLY a JSON object: {\"type\": str, \"topics\": [str, ...]}.\n"
    "\n"
    "type is one of:\n"
    '- "sermon": ONE speaker teaching from Scripture for most of the '
    "recording: Sunday sermons, short sermon-devotionals, and talks at a "
    "conference, seminar or class. Brief banter, introductions or a prayer "
    "by someone else at the start does not change this.\n"
    '- "discussion": several speakers in conversation for a substantial part '
    "of the recording: a panel, Q&A session, interview or roundtable.\n"
    '- "other": not teaching at all: prayer meetings, announcements, '
    "testimonies, music, promos, event recaps.\n"
    "\n"
    f"topics: 3 to {MAX_TOPICS} topics the recording substantially teaches on, "
    "most central first, chosen ONLY from this exact list (copy names "
    "exactly):\n" + "\n".join(f"- {t}" for t in TOPICS)
)


def sample_transcript(transcript: str) -> str:
    """Opening, middle and ending of a long transcript; short ones whole."""
    text = transcript.strip()
    if len(text) <= _SAMPLE_CHARS:
        return text
    mid = len(text) // 2 - _MIDDLE_CHARS // 2
    return (
        f"{text[:_OPENING_CHARS]}\n\n[...]\n\n"
        f"{text[mid : mid + _MIDDLE_CHARS]}\n\n[...]\n\n"
        f"{text[-_ENDING_CHARS:]}"
    )


def build_analysis_prompt(*, title: str, transcript: str) -> dict:
    return {
        "system": SYSTEM_PROMPT,
        "user": (
            f"Title: {title}\n\n"
            f"Transcript sample (opening, middle and ending):\n\n"
            f"{sample_transcript(transcript)}"
        ),
    }


_TOPIC_LOOKUP = {t.lower(): t for t in TOPICS}


def parse_analysis(content: str) -> tuple[str, list[str]]:
    """Validate the model's JSON into (content_type, topics).

    Unknown topics are dropped rather than failing the whole call; an
    unknown type raises because there is no safe default for it.
    """
    data = _parse_json_object(content)
    content_type = str(data.get("type") or "").strip().lower()
    if content_type not in CONTENT_TYPES:
        raise RuntimeError(f"LLM returned an unknown type: {content[:200]!r}")
    topics: list[str] = []
    raw_topics = data.get("topics")
    for raw in raw_topics if isinstance(raw_topics, list) else []:
        topic = _TOPIC_LOOKUP.get(str(raw).strip().lower())
        if topic and topic not in topics:
            topics.append(topic)
    return content_type, topics[:MAX_TOPICS]


class ChatAnalysisProvider:
    """Any OpenAI-compatible chat endpoint (OpenAI, Groq, ...)."""

    def __init__(self, api_key: str, base_url: str, model: str) -> None:
        self._api_key = api_key
        self._base_url = base_url
        self.model_name = model

    async def complete(self, system: str, user: str) -> str:
        from openai import AsyncOpenAI

        # Close the client inside this event loop: the backfill runs one asyncio.run per sermon.
        async with AsyncOpenAI(api_key=self._api_key, base_url=self._base_url) as client:
            # No temperature: reasoning models such as gpt-5-nano reject it.
            response = await client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            )
        content = response.choices[0].message.content
        if not content:
            raise RuntimeError("LLM returned an empty response")
        return content


class MockAnalysisProvider:
    """Deterministic offline result (dev/tests only)."""

    model_name = "mock-analysis"

    async def complete(self, system: str, user: str) -> str:
        return '{"type": "sermon", "topics": ["The Gospel", "Grace"]}'


def build_analysis_provider(
    model: str | None = None,
) -> ChatAnalysisProvider | MockAnalysisProvider:
    """ANALYSIS_* when its key is set, else the chat LLM (LLM_*), else mock."""
    settings = get_settings()
    if settings.analysis_api_key:
        return ChatAnalysisProvider(
            settings.analysis_api_key,
            settings.analysis_base_url,
            model or settings.analysis_model,
        )
    if settings.llm_api_key:
        return ChatAnalysisProvider(
            settings.llm_api_key, settings.llm_base_url, model or settings.llm_model
        )
    print("[analysis] No ANALYSIS_API_KEY or LLM_API_KEY — using mock provider (dev only)")
    return MockAnalysisProvider()


async def suggest_analysis(sermon: Sermon, provider) -> tuple[str, list[str]]:
    """Ask the model for (content_type, topics) without saving anything."""
    prompt = build_analysis_prompt(
        title=sermon.youtube_title or sermon.title,
        transcript=sermon.transcript or "",
    )
    return parse_analysis(await provider.complete(prompt["system"], prompt["user"]))


async def analyze_sermon(db: Session, sermon: Sermon, provider) -> None:
    """Classify and tag a sermon with a ready transcript, then commit."""
    if sermon.transcript_status != "ready" or not (sermon.transcript or "").strip():
        return
    sermon.content_type, sermon.topics = await suggest_analysis(sermon, provider)
    sermon.content_analyzed_at = datetime.now(timezone.utc)
    db.commit()
