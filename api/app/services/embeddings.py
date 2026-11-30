"""Embedding provider abstraction + mock/OpenAI-compatible impls.

Turns text chunks into vectors for the sermon archive index ("Ask the
archive"). The OpenAI-compatible provider works against any endpoint that
speaks the OpenAI embeddings protocol. When no API key is configured, a
deterministic mock provider keeps dev flows and tests fully offline —
the same pattern as follow_up.py.
"""

from __future__ import annotations

import abc
import asyncio
import hashlib

from app.config import get_settings
from app.models.sermon_chunk import EMBEDDING_DIMENSIONS

# Small pause between mock calls so UI flows show a loading state (dev only).
MOCK_DELAY_SECONDS = 0.2


def _make_client(api_key: str, base_url: str):
    """Indirection so tests can stub client construction."""
    from openai import AsyncOpenAI

    return AsyncOpenAI(api_key=api_key, base_url=base_url)


class EmbeddingProvider(abc.ABC):
    """Embeds a batch of texts into fixed-dimension vectors."""

    provider_name: str
    model_name: str

    @abc.abstractmethod
    async def embed(self, texts: list[str]) -> list[list[float]]: ...


class OpenAICompatibleEmbeddingProvider(EmbeddingProvider):
    """Embeds via any OpenAI-compatible /embeddings endpoint."""

    provider_name = "openai_compatible"

    def __init__(self, api_key: str, base_url: str, model: str) -> None:
        self._api_key = api_key
        self._base_url = base_url
        self.model_name = model

    async def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []

        client = _make_client(self._api_key, self._base_url)
        response = await client.embeddings.create(
            # Ask for the column's size: Gemini defaults to 3072, OpenAI 3-small to 1536.
            model=self.model_name, input=texts, dimensions=EMBEDDING_DIMENSIONS
        )
        vectors = [item.embedding for item in response.data]

        if len(vectors) != len(texts):
            # Never include content in errors.
            raise RuntimeError(
                f"Embedding provider returned {len(vectors)} vectors "
                f"for {len(texts)} texts"
            )
        for vector in vectors:
            if len(vector) != EMBEDDING_DIMENSIONS:
                raise RuntimeError(
                    f"Embedding provider returned a vector of dimension "
                    f"{len(vector)}, expected {EMBEDDING_DIMENSIONS}"
                )
        return vectors


class MockEmbeddingProvider(EmbeddingProvider):
    """Deterministic hash-based embeddings (dev only — never semantically
    meaningful, just stable and offline)."""

    provider_name = "mock"
    model_name = "mock-embeddings"

    def __init__(self, delay_seconds: float = MOCK_DELAY_SECONDS) -> None:
        self._delay = delay_seconds

    async def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        await asyncio.sleep(self._delay)
        return [self._embed_one(text) for text in texts]

    @staticmethod
    def _embed_one(text: str) -> list[float]:
        # SHA-256 yields exactly 32 bytes; 32 * 48 = 1536 floats.
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        vector: list[float] = []
        while len(vector) < EMBEDDING_DIMENSIONS:
            for byte in digest:
                vector.append(byte / 255.0)
                if len(vector) == EMBEDDING_DIMENSIONS:
                    break
        return vector


def build_embedding_provider() -> EmbeddingProvider:
    """Pick the real provider when a key is set, else the mock (dev only)."""
    settings = get_settings()
    if settings.embedding_api_key:
        return OpenAICompatibleEmbeddingProvider(
            api_key=settings.embedding_api_key,
            base_url=settings.embedding_base_url,
            model=settings.embedding_model,
        )
    print("[archive] No EMBEDDING_API_KEY set — using mock provider (dev only)")
    return MockEmbeddingProvider()
