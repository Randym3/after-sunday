from app.config import Settings, get_settings


def test_web_origin_can_be_configured(monkeypatch):
    monkeypatch.setenv("WEB_ORIGIN", "https://app.example.com")
    get_settings.cache_clear()
    try:
        assert get_settings().web_origin == "https://app.example.com"
    finally:
        get_settings.cache_clear()


def test_web_origin_defaults_to_localhost():
    get_settings.cache_clear()
    try:
        assert get_settings().web_origin == "http://localhost:3000"
    finally:
        get_settings.cache_clear()


def test_embedding_defaults(monkeypatch):
    for name in ("EMBEDDING_BASE_URL", "EMBEDDING_API_KEY", "EMBEDDING_MODEL"):
        monkeypatch.delenv(name, raising=False)
    # Code defaults only: ignore the developer's api/.env.
    settings = Settings(_env_file=None)
    assert settings.embedding_base_url == "https://api.openai.com/v1"
    assert settings.embedding_api_key == ""
    assert settings.embedding_model == "text-embedding-3-small"


def test_embedding_can_be_configured(monkeypatch):
    monkeypatch.setenv("EMBEDDING_API_KEY", "sk-test")
    monkeypatch.setenv("EMBEDDING_MODEL", "text-embedding-3-large")
    get_settings.cache_clear()
    try:
        settings = get_settings()
        assert settings.embedding_api_key == "sk-test"
        assert settings.embedding_model == "text-embedding-3-large"
    finally:
        get_settings.cache_clear()
