import pytest
from pydantic import ValidationError

from app.config import Settings


def test_settings_reads_env_and_defaults(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setenv("TOP_K", "7")
    monkeypatch.delenv("SCORE_THRESHOLD", raising=False)
    s = Settings()
    assert s.gemini_api_key == "k"
    assert s.top_k == 7
    assert s.gemini_live_model == "gemini-3.8-live"
    assert s.gemini_embed_model == "gemini-embedding-2"
    assert s.gemini_api_version == "v1beta"
    assert s.embed_dim == 768
    assert s.score_threshold == 0.68
    assert s.max_sessions == 3
    assert (s.data_dir / "duplicate_groups.json").exists()


def test_settings_requires_secrets(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(ValidationError):
        Settings()


def test_auth_settings_defaults(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    s = Settings()
    assert s.app_env == "development"
    assert s.mailer == "console"
    assert s.access_token_ttl_s == 900
    assert s.refresh_token_ttl_days == 30
    assert s.otp_ttl_s == 600
    assert s.otp_max_attempts == 5
    assert s.otp_resend_cooldown_s == 60
    assert s.login_fail_limit == 5
    assert s.login_fail_window_s == 900
    assert s.mail_send_limit == 10
    assert s.mail_send_window_s == 3600
    assert s.mail_from.endswith("<noreply@sonktx.io.vn>")


def test_production_rejects_console_mailer(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("MAILER", "console")
    with pytest.raises(ValidationError, match="MAILER=console"):
        Settings()


def test_resend_mailer_requires_api_key(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setenv("MAILER", "resend")
    with pytest.raises(ValidationError, match="RESEND_API_KEY"):
        Settings()
    monkeypatch.setenv("RESEND_API_KEY", "re_123")
    assert Settings().mailer == "resend"


def test_jwt_secret_must_be_long_enough(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setenv("JWT_SECRET", "short")
    with pytest.raises(ValidationError, match="JWT_SECRET"):
        Settings()


def test_web_search_flag_defaults_on_and_reads_env(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.delenv("WEB_SEARCH_ENABLED", raising=False)
    assert Settings().web_search_enabled is True
    monkeypatch.setenv("WEB_SEARCH_ENABLED", "false")
    assert Settings().web_search_enabled is False
