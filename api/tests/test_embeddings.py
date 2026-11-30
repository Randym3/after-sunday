"""Tests for the embedding provider abstraction (no network access)."""
import asyncio

import pytest

from app.config import get_settings
from app.models.sermon_chunk import EMBEDDING_DIMENSIONS
from app.services.embeddings import (
    MockEmbeddingProvider,
    OpenAICompatibleEmbeddingProvider,
    build_embedding_provider,
)


def _fake_client(monkeypatch, vectors):
    """Install a fake AsyncOpenAI-compatible client returning `vectors`."""

    class FakeEmbeddings:
        async def create(self, *, model, input, dimensions):
            assert dimensions == 1536  # always request the pgvector column size
            self.model = model
            self.input = list(input)
            return type(
                "Response",
                (),
                {
                    "data": [
                        type("Datum", (), {"embedding": v})() for v in vectors
                    ]
                },
            )()

    class FakeClient:
        def __init__(self, *args, **kwargs):
            self.embeddings = FakeEmbeddings()

    captured = {}

    def _make(api_key, base_url):
        captured["api_key"] = api_key
        captured["base_url"] = base_url
        return FakeClient()

    monkeypatch.setattr("app.services.embeddings._make_client", _make)
    return captured


def test_mock_provider_is_deterministic():
    provider = MockEmbeddingProvider()
    a = asyncio.run(provider.embed(["hello world"]))
    b = asyncio.run(provider.embed(["hello world"]))
    assert a == b
    assert len(a[0]) == EMBEDDING_DIMENSIONS


def test_mock_provider_distinguishes_texts():
    provider = MockEmbeddingProvider()
    vectors = asyncio.run(provider.embed(["forgiveness", "grace"]))
    assert vectors[0] != vectors[1]


def test_mock_provider_empty_batch():
    assert asyncio.run(MockEmbeddingProvider().embed([])) == []


def test_openai_provider_returns_ordered_vectors(monkeypatch):
    provider = OpenAICompatibleEmbeddingProvider(
        api_key="sk-test",
        base_url="https://example.com/v1",
        model="fake-model",
    )
    vecs = [[0.1] * EMBEDDING_DIMENSIONS, [0.2] * EMBEDDING_DIMENSIONS]
    captured = _fake_client(monkeypatch, vecs)

    result = asyncio.run(provider.embed(["a", "b"]))
    assert result == vecs
    assert captured["api_key"] == "sk-test"
    assert captured["base_url"] == "https://example.com/v1"


def test_openai_provider_rejects_wrong_dimension(monkeypatch):
    provider = OpenAICompatibleEmbeddingProvider(
        api_key="sk-test", base_url="https://example.com/v1", model="fake-model"
    )
    _fake_client(monkeypatch, [[0.0] * (EMBEDDING_DIMENSIONS - 1)])
    with pytest.raises(RuntimeError, match="dimension"):
        asyncio.run(provider.embed(["hello"]))


def test_openai_provider_rejects_length_mismatch(monkeypatch):
    provider = OpenAICompatibleEmbeddingProvider(
        api_key="sk-test", base_url="https://example.com/v1", model="fake-model"
    )
    _fake_client(monkeypatch, [[0.0] * EMBEDDING_DIMENSIONS])
    with pytest.raises(RuntimeError, match="returned 1 vectors for 2 texts"):
        asyncio.run(provider.embed(["a", "b"]))


def test_openai_provider_empty_batch_skips_client(monkeypatch):
    provider = OpenAICompatibleEmbeddingProvider(
        api_key="sk-test", base_url="https://example.com/v1", model="fake-model"
    )

    def _boom(api_key, base_url):
        raise AssertionError("client must not be created for an empty batch")

    monkeypatch.setattr("app.services.embeddings._make_client", _boom)
    assert asyncio.run(provider.embed([])) == []


def test_build_provider_uses_mock_without_key(monkeypatch):
    monkeypatch.setenv("EMBEDDING_API_KEY", "")
    get_settings.cache_clear()
    try:
        provider = build_embedding_provider()
        assert isinstance(provider, MockEmbeddingProvider)
    finally:
        get_settings.cache_clear()


def test_build_provider_uses_openai_with_key(monkeypatch):
    monkeypatch.setenv("EMBEDDING_API_KEY", "sk-test")
    monkeypatch.setenv("EMBEDDING_MODEL", "text-embedding-3-small")  # api/.env may pick another model
    get_settings.cache_clear()
    try:
        provider = build_embedding_provider()
        assert isinstance(provider, OpenAICompatibleEmbeddingProvider)
        assert provider.model_name == "text-embedding-3-small"
        assert provider.provider_name == "openai_compatible"
    finally:
        get_settings.cache_clear()
