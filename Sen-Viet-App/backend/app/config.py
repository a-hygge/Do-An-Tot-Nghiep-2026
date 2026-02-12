from pathlib import Path
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings

DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent / "data"


class Settings(BaseSettings):
    """Cấu hình đọc từ biến môi trường (tên biến = tên trường viết hoa)."""

    gemini_api_key: str
    gemini_live_model: str = "gemini-3.8-live"
    gemini_api_version: str = "v1beta"
    gemini_voice: str = "Kore"
    gemini_embed_model: str = "gemini-embedding-2"
    embed_dim: int = 768
    qdrant_url: str = "http://localhost:6333"
    collection: str = "vietcue_qa_v1"
    data_dir: Path = DEFAULT_DATA_DIR
    top_k: int = 5
    score_threshold: float = 0.68  # chọn từ đánh giá truy hồi ngày 2026-12-03, xem docs/eval khi có
    search_timeout_s: float = 3.0
    max_sessions: int = 3
    web_search_enabled: bool = True  # bật Google Search khi kho không có kết quả; tắt nhanh bằng WEB_SEARCH_ENABLED=false

    # Cơ sở dữ liệu và xác thực
    database_url: str
    jwt_secret: str
    app_env: Literal["development", "production"] = "development"
    google_web_client_id: str = ""
    access_token_ttl_s: int = 900
    refresh_token_ttl_days: int = 30
    otp_ttl_s: int = 600
    otp_max_attempts: int = 5
    otp_resend_cooldown_s: int = 60
    login_fail_limit: int = 5
    login_fail_window_s: int = 900

    # Email
    mailer: Literal["console", "resend"] = "console"
    resend_api_key: str = ""
    mail_from: str = "VietCuE Voicebot <noreply@sonktx.io.vn>"
    mail_send_limit: int = 10
    mail_send_window_s: int = 3600

    @model_validator(mode="after")
    def _check_security(self) -> "Settings":
        if len(self.jwt_secret) < 32:
            raise ValueError("JWT_SECRET must be at least 32 characters")
        if self.app_env == "production" and self.mailer == "console":
            raise ValueError("MAILER=console is not allowed when APP_ENV=production")
        if self.mailer == "resend" and not self.resend_api_key:
            raise ValueError("RESEND_API_KEY is required when MAILER=resend")
        return self
