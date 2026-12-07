from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
    )

    database_url: str = (
        "postgresql+psycopg://after_sunday:after_sunday@localhost:5433/after_sunday"
    )
    supabase_url: str = ""
    supabase_publishable_key: str = ""
    # Modulate Velma Transcribe API key. When set, real transcription runs
    # through Velma; when empty, the mock provider is used (dev only).
    modulate_api_key: str = ""
    # Text LLM used for follow-up draft generation. Any OpenAI-compatible
    # endpoint works (Groq, OpenRouter, GitHub Models, NVIDIA NIM, ...) via
    # the openai SDK's base_url. When llm_api_key is empty, the mock provider
    # is used (dev only).
    llm_base_url: str = "https://api.groq.com/openai/v1"
    llm_api_key: str = ""
    llm_model: str = "openai/gpt-oss-20b"
    # Embeddings for the sermon archive index ("Ask the archive"). Any
    # OpenAI-compatible endpoint works via the openai SDK's base_url. When
    # embedding_api_key is empty, the mock provider is used (dev only).
    embedding_base_url: str = "https://api.openai.com/v1"
    embedding_api_key: str = ""
    embedding_model: str = "text-embedding-3-small"
    # Sermon type + topic tagging (app/services/sermon_analysis.py). When
    # analysis_api_key is empty it falls back to the chat LLM (llm_*).
    analysis_base_url: str = "https://api.openai.com/v1"
    analysis_api_key: str = ""
    analysis_model: str = "gpt-5-nano"
    # Resend is used for test sends in the first email-delivery slice.
    resend_api_key: str = ""
    email_from: str = ""
    # Master key for encrypting sensitive in-app settings (e.g. the stored
    # Resend key) at rest. Generate with:
    #   python -c "import secrets; print(secrets.token_urlsafe(48))"
    # When empty, sensitive settings are stored in plaintext (dev only).
    secret_key: str = ""
    # Where the local-disk storage backend keeps uploaded files, relative to
    # the api/ directory. Production swaps in S3/R2 behind the same backend.
    storage_root: str = "storage"
    # Origin of the frontend web app, used for CORS. Defaults to the local
    # dev server; production sets this to the public HTTPS origin.
    web_origin: str = "http://localhost:3000"


@lru_cache
def get_settings() -> Settings:
    return Settings()
