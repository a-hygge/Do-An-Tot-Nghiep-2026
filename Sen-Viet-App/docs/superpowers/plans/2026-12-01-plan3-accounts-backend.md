# Plan 3: Tài khoản (G1), phần backend

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Backend có Postgres, đăng ký / đăng nhập bằng email + mật khẩu, xác nhận email và đặt lại mật khẩu bằng OTP 6 số, đăng nhập Google (phía server), JWT + refresh token, và `/ws/voice` xác thực bằng JWT thay cho `APP_TOKEN`.

**Architecture:** `AuthService` (một lớp, mỗi thao tác tự mở session DB) nằm sau các route FastAPI mỏng. Các phụ thuộc bên ngoài đứng sau interface: `Mailer` (`ConsoleMailer` | `ResendMailer`) và `GoogleVerifier`, nên test dùng bản giả. Postgres chạy trong docker compose; schema do Alembic quản lý và test chạy trên Postgres thật.

**Tech Stack:** FastAPI, SQLAlchemy 2.0 async + asyncpg, Alembic, argon2-cffi, PyJWT, google-auth, httpx, pytest + pytest-asyncio, Postgres 16.

**Spec:** `docs/superpowers/specs/2026-12-01-accounts-memory-design.md` (mục 3, 4, 5.1, 7, 8, 9.1). Plan này **không** gồm: lịch sử và ghi nhớ (G2, G3), app Android (Plan 4), deploy (G0, G4).

**Quy ước:**
- Lệnh chạy trong **Git Bash** từ `E:/Do-an-2026/vn-culture-voicebot` trừ khi ghi khác. Python dùng `backend/.venv`; lệnh test: `cd backend && PYTHONIOENCODING=utf-8 .venv/Scripts/python -m pytest ...`.
- **Docker Desktop phải đang chạy** và container `postgres` phải khoẻ trước khi chạy test có DB (Task 2 Step 3). Nếu Docker không chạy, **dừng và báo lại**, đừng sửa test.
- Mỗi commit kết thúc bằng dòng `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`.
- Không bao giờ in, ghi log hay commit nội dung `.env`.

---

## Cấu trúc file sau Plan 3

```
backend/
├── alembic.ini
├── migrations/{env.py, script.py.mako, versions/0001_accounts.py}
├── app/
│   ├── config.py                 # + cấu hình auth/mail/DB, bỏ app_token
│   ├── db.py                     # Base, make_engine, make_session_factory
│   ├── models.py                 # User, EmailOtp, RefreshToken
│   ├── main.py                   # + auth_service, JWT cho /ws/voice
│   └── auth/
│       ├── __init__.py
│       ├── errors.py             # AuthError + bảng mã lỗi
│       ├── passwords.py          # Argon2id
│       ├── tokens.py             # JWT access, refresh token, authenticate_header
│       ├── ratelimit.py          # SlidingWindowLimiter
│       ├── mailer.py             # Mailer, ConsoleMailer, ResendMailer, render_otp_email
│       ├── otp.py                # issue_otp, verify_otp
│       ├── google.py             # GoogleVerifier
│       ├── service.py            # AuthService
│       └── routes.py             # router, install_error_handlers
├── scripts/mic_client.py         # đăng nhập bằng email/mật khẩu
└── tests/{conftest.py, helpers.py, fakes.py, test_*.py}
docker-compose.dev.yml            # + postgres
.env.example, README.md, backend/Dockerfile
```

---

### Task 1: Dependency, cấu hình và test env cơ bản

**Files:**
- Modify: `backend/pyproject.toml`, `backend/app/config.py`, `backend/tests/test_config.py`
- Create: `backend/tests/conftest.py`

- [ ] **Step 1: Sửa `backend/pyproject.toml`**: thay khối `dependencies`, `optional-dependencies` và `tool.setuptools` như sau (giữ nguyên các mục còn lại)

```toml
dependencies = [
    "fastapi>=0.115",
    "uvicorn[standard]>=0.30",
    "google-genai>=3.6,<4",
    "qdrant-client>=1.17,<1.18",
    "pydantic[email]>=2.8",
    "pydantic-settings>=2.4",
    "sqlalchemy[asyncio]>=2.0.30",
    "asyncpg>=0.29",
    "alembic>=1.13",
    "argon2-cffi>=23.1",
    "pyjwt>=2.8",
    "google-auth>=2.30",
    "requests>=2.31",
    "httpx>=0.27",
]

[project.optional-dependencies]
dev = ["pytest>=8", "pytest-asyncio>=0.24"]
client = ["sounddevice>=0.5", "websockets>=13"]

[tool.setuptools.packages.find]
include = ["app*"]
```

(Xoá dòng cũ `[tool.setuptools]` / `packages = ["app"]`, vì nó không gồm gói con `app.auth`.)

- [ ] **Step 2: Cài lại**

```bash
cd backend
.venv/Scripts/python -m pip install -q -e ".[dev,client]"
.venv/Scripts/python -c "import sqlalchemy, asyncpg, alembic, argon2, jwt, google.oauth2.id_token, email_validator; print('deps-ok')"
```

Expected: in `deps-ok`.

- [ ] **Step 3: Tạo `backend/tests/conftest.py`** (đặt biến môi trường mặc định cho mọi test)

```python
import pytest


@pytest.fixture(autouse=True)
def _base_env(monkeypatch):
    """Mọi test dùng cùng JWT_SECRET và DATABASE_URL; không bị ảnh hưởng bởi môi trường máy."""
    monkeypatch.setenv("JWT_SECRET", "test-secret-test-secret-test-secret-123456")
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql+asyncpg://voicebot:voicebot@localhost:5433/voicebot_test"
    )
    for name in ("APP_ENV", "MAILER", "RESEND_API_KEY", "GOOGLE_WEB_CLIENT_ID"):
        monkeypatch.delenv(name, raising=False)
```

- [ ] **Step 4: Thêm test vào cuối `backend/tests/test_config.py`** (rồi chạy, thấy fail)

```python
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
```

Run: `.venv/Scripts/python -m pytest tests/test_config.py -v`
Expected: 4 test mới FAIL (thiếu field), 2 test cũ vẫn pass.

- [ ] **Step 5: Sửa `backend/app/config.py`**: ghi đè toàn file

```python
from pathlib import Path
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings

DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent / "data"


class Settings(BaseSettings):
    """Cấu hình đọc từ biến môi trường (tên biến = tên trường viết hoa)."""

    gemini_api_key: str
    app_token: str = ""  # sẽ bỏ ở Task 9
    gemini_live_model: str = "gemini-3.8-live"
    gemini_api_version: str = "v1beta"
    gemini_voice: str = "Kore"
    gemini_embed_model: str = "gemini-embedding-2"
    embed_dim: int = 768
    qdrant_url: str = "http://localhost:6333"
    collection: str = "vietcue_qa_v1"
    data_dir: Path = DEFAULT_DATA_DIR
    top_k: int = 5
    score_threshold: float = 0.6
    search_timeout_s: float = 3.0
    max_sessions: int = 3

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
```

- [ ] **Step 6: Chạy toàn bộ test**

Run: `.venv/Scripts/python -m pytest -q`
Expected: tất cả pass (các test cũ không cần đổi vì `conftest.py` cấp `JWT_SECRET` và `DATABASE_URL`).

- [ ] **Step 7: Commit**

```bash
cd ..
git add backend/pyproject.toml backend/app/config.py backend/tests/test_config.py backend/tests/conftest.py
git commit -m "feat(backend): auth/mail/db settings with production safety checks" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 2: Postgres, mô hình dữ liệu và Alembic

**Files:**
- Create: `backend/app/db.py`, `backend/app/models.py`, `backend/alembic.ini`, `backend/migrations/env.py`, `backend/migrations/script.py.mako`, `backend/migrations/versions/0001_accounts.py`, `backend/tests/test_db_schema.py`
- Modify: `docker-compose.dev.yml`, `backend/tests/conftest.py`

- [ ] **Step 1: Thêm service `postgres` vào `docker-compose.dev.yml`**: chèn dưới `services:` (cùng cấp với `qdrant`) và thêm volume ở cuối file

```yaml
  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: voicebot
      POSTGRES_PASSWORD: voicebot
      POSTGRES_DB: voicebot
    ports:
      - "5433:5432"
    volumes:
      - postgres_dev:/var/lib/postgresql/data
    mem_limit: 256m
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U voicebot -d voicebot"]
      interval: 5s
      timeout: 3s
      retries: 20
```

Khối `volumes:` cuối file trở thành:

```yaml
volumes:
  qdrant_dev: {}
  postgres_dev: {}
```

- [ ] **Step 2: Kiểm tra YAML**

Run: `docker compose -f docker-compose.dev.yml config --quiet && echo compose-ok`
Expected: `compose-ok`.

- [ ] **Step 3: Khởi động Postgres**

Run: `docker compose -f docker-compose.dev.yml up -d postgres --wait`
Expected: container `postgres` ở trạng thái `healthy`. Nếu Docker không chạy hoặc cổng 5433 bị chiếm, **dừng và báo lại**.

- [ ] **Step 4: Viết `backend/app/db.py`**

```python
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


def make_engine(url: str) -> AsyncEngine:
    return create_async_engine(url, pool_pre_ping=True)


def make_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)
```

- [ ] **Step 5: Viết `backend/app/models.py`**

```python
import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


def _uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = _uuid_pk()
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False)
    password_hash: Mapped[str | None] = mapped_column(Text)
    display_name: Mapped[str] = mapped_column(String(60), nullable=False)
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    google_sub: Mapped[str | None] = mapped_column(String(255), unique=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class EmailOtp(Base):
    __tablename__ = "email_otps"
    __table_args__ = (
        CheckConstraint("purpose in ('verify_email','reset_password')", name="ck_email_otps_purpose"),
        Index("ix_email_otps_user_purpose_created", "user_id", "purpose", "created_at"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    purpose: Mapped[str] = mapped_column(String(20), nullable=False)
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"
    __table_args__ = (Index("ix_refresh_tokens_user_id", "user_id"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    replaced_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
```

- [ ] **Step 6: Tạo `backend/alembic.ini`**

```ini
[alembic]
script_location = migrations
prepend_sys_path = .
sqlalchemy.url =
```

- [ ] **Step 7: Tạo `backend/migrations/env.py`**

```python
import asyncio
import os

from alembic import context
from sqlalchemy.ext.asyncio import create_async_engine

import app.models  # noqa: F401  (đăng ký các bảng vào metadata)
from app.db import Base

config = context.config
target_metadata = Base.metadata


def _url() -> str:
    return config.get_main_option("sqlalchemy.url") or os.environ["DATABASE_URL"]


def run_migrations_offline() -> None:
    context.configure(url=_url(), target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def _run(connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    engine = create_async_engine(_url())
    async with engine.connect() as connection:
        await connection.run_sync(_run)
    await engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
```

- [ ] **Step 8: Tạo `backend/migrations/script.py.mako`**

```mako
"""${message}

Revision ID: ${up_revision}
Revises: ${down_revision | comma,n}
"""
from alembic import op
import sqlalchemy as sa
${imports if imports else ""}

revision = ${repr(up_revision)}
down_revision = ${repr(down_revision)}
branch_labels = ${repr(branch_labels)}
depends_on = ${repr(depends_on)}


def upgrade() -> None:
    ${upgrades if upgrades else "pass"}


def downgrade() -> None:
    ${downgrades if downgrades else "pass"}
```

- [ ] **Step 9: Tạo `backend/migrations/versions/0001_accounts.py`**

```python
"""accounts: users, email_otps, refresh_tokens

Revision ID: 0001
Revises:
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def _pk() -> sa.Column:
    return sa.Column(
        "id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")
    )


def _created_at() -> sa.Column:
    return sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def upgrade() -> None:
    op.create_table(
        "users",
        _pk(),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("password_hash", sa.Text()),
        sa.Column("display_name", sa.String(60), nullable=False),
        sa.Column("email_verified_at", sa.DateTime(timezone=True)),
        sa.Column("google_sub", sa.String(255)),
        _created_at(),
        sa.UniqueConstraint("email", name="uq_users_email"),
        sa.UniqueConstraint("google_sub", name="uq_users_google_sub"),
    )
    op.create_table(
        "email_otps",
        _pk(),
        sa.Column(
            "user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("purpose", sa.String(20), nullable=False),
        sa.Column("code_hash", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("consumed_at", sa.DateTime(timezone=True)),
        _created_at(),
        sa.CheckConstraint("purpose in ('verify_email','reset_password')", name="ck_email_otps_purpose"),
    )
    op.create_index("ix_email_otps_user_purpose_created", "email_otps", ["user_id", "purpose", "created_at"])
    op.create_table(
        "refresh_tokens",
        _pk(),
        sa.Column(
            "user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.Column("replaced_by", postgresql.UUID(as_uuid=True)),
        _created_at(),
        sa.UniqueConstraint("token_hash", name="uq_refresh_tokens_token_hash"),
    )
    op.create_index("ix_refresh_tokens_user_id", "refresh_tokens", ["user_id"])


def downgrade() -> None:
    op.drop_table("refresh_tokens")
    op.drop_table("email_otps")
    op.drop_table("users")
```

- [ ] **Step 10: Thêm fixture DB vào `backend/tests/conftest.py`**: thêm các import và fixture sau (giữ nguyên fixture `_base_env`)

```python
import asyncio
import os
from pathlib import Path

import asyncpg
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

TEST_DB_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+asyncpg://voicebot:voicebot@localhost:5433/voicebot_test"
)
BACKEND_DIR = Path(__file__).resolve().parents[1]


def _ensure_database() -> None:
    url = make_url(TEST_DB_URL)

    async def go() -> None:
        conn = await asyncpg.connect(
            user=url.username, password=url.password, host=url.host, port=url.port, database="postgres"
        )
        try:
            exists = await conn.fetchval("SELECT 1 FROM pg_database WHERE datname = $1", url.database)
            if not exists:
                await conn.execute(f'CREATE DATABASE "{url.database}"')
        finally:
            await conn.close()

    asyncio.run(go())


@pytest.fixture(scope="session")
def pg_url() -> str:
    """Tạo DB test (nếu chưa có) và đưa schema về bản mới nhất bằng Alembic."""
    try:
        _ensure_database()
    except OSError as exc:
        pytest.fail(
            "Không kết nối được Postgres test. Chạy: "
            f"docker compose -f docker-compose.dev.yml up -d postgres --wait  ({exc})"
        )
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    cfg.set_main_option("sqlalchemy.url", TEST_DB_URL)
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    return TEST_DB_URL


@pytest.fixture
async def engine(pg_url):
    eng = create_async_engine(pg_url)
    async with eng.begin() as conn:
        tables = (
            await conn.execute(
                text("SELECT tablename FROM pg_tables WHERE schemaname = 'public' AND tablename <> 'alembic_version'")
            )
        ).scalars().all()
        if tables:
            await conn.execute(text("TRUNCATE " + ", ".join(tables) + " RESTART IDENTITY CASCADE"))
    yield eng
    await eng.dispose()


@pytest.fixture
async def session_factory(engine):
    return async_sessionmaker(engine, expire_on_commit=False)
```

- [ ] **Step 11: Viết test `backend/tests/test_db_schema.py`**

```python
import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError

from app.models import EmailOtp, RefreshToken, User

NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)


async def test_user_roundtrip_and_defaults(session_factory):
    async with session_factory() as s:
        s.add(User(email="a@example.com", display_name="A"))
        await s.commit()
    async with session_factory() as s:
        user = (await s.execute(select(User))).scalar_one()
    assert isinstance(user.id, uuid.UUID)
    assert user.password_hash is None and user.email_verified_at is None and user.google_sub is None
    assert user.created_at is not None


async def test_email_and_google_sub_are_unique(session_factory):
    async with session_factory() as s:
        s.add(User(email="a@example.com", display_name="A", google_sub="g1"))
        await s.commit()
    async with session_factory() as s:
        s.add(User(email="a@example.com", display_name="B"))
        with pytest.raises(IntegrityError):
            await s.commit()
    async with session_factory() as s:
        s.add(User(email="b@example.com", display_name="B", google_sub="g1"))
        with pytest.raises(IntegrityError):
            await s.commit()


async def test_children_cascade_when_user_deleted(session_factory):
    async with session_factory() as s:
        user = User(email="a@example.com", display_name="A")
        s.add(user)
        await s.flush()
        s.add(EmailOtp(user_id=user.id, purpose="verify_email", code_hash="x", expires_at=NOW, created_at=NOW))
        s.add(RefreshToken(user_id=user.id, token_hash="h", expires_at=NOW, created_at=NOW))
        await s.commit()
    async with session_factory() as s:
        await s.execute(delete(User))
        await s.commit()
        assert (await s.execute(select(func.count()).select_from(EmailOtp))).scalar_one() == 0
        assert (await s.execute(select(func.count()).select_from(RefreshToken))).scalar_one() == 0


async def test_otp_purpose_is_constrained(session_factory):
    async with session_factory() as s:
        user = User(email="a@example.com", display_name="A")
        s.add(user)
        await s.flush()
        s.add(EmailOtp(user_id=user.id, purpose="other", code_hash="x", expires_at=NOW, created_at=NOW))
        with pytest.raises(IntegrityError):
            await s.commit()
```

- [ ] **Step 12: Chạy test**

Run: `cd backend && PYTHONIOENCODING=utf-8 .venv/Scripts/python -m pytest tests/test_db_schema.py -v`
Expected: 4 test pass. (Lần đầu fixture `pg_url` tạo DB `voicebot_test` và chạy migration.) Sau đó chạy `.venv/Scripts/python -m pytest -q`: tất cả pass.

- [ ] **Step 13: Commit**

```bash
cd ..
git add docker-compose.dev.yml backend/alembic.ini backend/migrations backend/app/db.py backend/app/models.py backend/tests/conftest.py backend/tests/test_db_schema.py
git commit -m "feat(backend): Postgres models, Alembic migration, DB test fixtures" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 3: Mật khẩu và token (`passwords.py`, `tokens.py`, `errors.py`)

**Files:**
- Create: `backend/app/auth/__init__.py`, `backend/app/auth/errors.py`, `backend/app/auth/passwords.py`, `backend/app/auth/tokens.py`, `backend/tests/test_passwords.py`, `backend/tests/test_tokens.py`, `backend/tests/test_errors.py`
- Modify: `backend/tests/conftest.py` (dùng tham số băm nhẹ khi test)

- [ ] **Step 1: Viết test**

`backend/tests/test_passwords.py`:
```python
from app.auth.passwords import burn_hash, hash_password, verify_password


def test_hash_and_verify():
    hashed = hash_password("mat-khau-1")
    assert hashed != "mat-khau-1" and hashed.startswith("$argon2id$")
    assert verify_password(hashed, "mat-khau-1") is True
    assert verify_password(hashed, "sai") is False


def test_hashes_use_unique_salt():
    assert hash_password("x" * 8) != hash_password("x" * 8)


def test_verify_rejects_garbage_hash():
    assert verify_password("not-a-hash", "mat-khau-1") is False


def test_burn_hash_does_not_raise():
    burn_hash("bat-ky-gi")
```

`backend/tests/test_tokens.py`:
```python
import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.auth.tokens import (
    TokenError,
    authenticate_header,
    create_access_token,
    decode_access_token,
    hash_refresh_token,
    new_refresh_token,
)

SECRET = "test-secret-test-secret-test-secret-123456"
NOW = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)
USER_ID = uuid.uuid4()


def make(ttl_s=900, secret=SECRET) -> str:
    return create_access_token(USER_ID, "Lan", secret, ttl_s, NOW)


def test_access_token_roundtrip():
    claims = decode_access_token(make(), SECRET, now=NOW + timedelta(seconds=10))
    assert claims.user_id == USER_ID and claims.name == "Lan"


def test_access_token_expires():
    with pytest.raises(TokenError):
        decode_access_token(make(ttl_s=900), SECRET, now=NOW + timedelta(seconds=900))


def test_access_token_rejects_wrong_secret_and_tampering():
    with pytest.raises(TokenError):
        decode_access_token(make(secret="khac" * 12), SECRET, now=NOW)
    with pytest.raises(TokenError):
        decode_access_token(make()[:-3] + "abc", SECRET, now=NOW)
    with pytest.raises(TokenError):
        decode_access_token("khong-phai-jwt", SECRET, now=NOW)


def test_access_token_requires_access_type():
    other = jwt.encode(
        {"sub": str(USER_ID), "name": "Lan", "typ": "refresh", "exp": int(NOW.timestamp()) + 100},
        SECRET,
        algorithm="HS256",
    )
    with pytest.raises(TokenError):
        decode_access_token(other, SECRET, now=NOW)


def test_authenticate_header():
    token = make()
    assert authenticate_header(f"Bearer {token}", SECRET, now=NOW).user_id == USER_ID
    for bad in (None, "", token, f"Basic {token}"):
        with pytest.raises(TokenError):
            authenticate_header(bad, SECRET, now=NOW)


def test_refresh_token_generation():
    raw, hashed = new_refresh_token()
    assert len(raw) >= 40 and len(hashed) == 64
    assert hash_refresh_token(raw) == hashed
    assert new_refresh_token()[0] != raw
```

`backend/tests/test_errors.py`:
```python
from app.auth.errors import AuthError


def test_error_table_maps_status_and_message():
    err = AuthError("email_taken")
    assert (err.code, err.status) == ("email_taken", 409)
    assert "đã được đăng ký" in err.message


def test_rate_limited_message_includes_retry_after():
    err = AuthError("rate_limited", retry_after=42)
    assert err.status == 429 and err.retry_after == 42 and "42" in err.message
```

- [ ] **Step 2: Chạy test để thấy fail**

Run: `cd backend && .venv/Scripts/python -m pytest tests/test_passwords.py tests/test_tokens.py tests/test_errors.py -q`
Expected: FAIL với `ModuleNotFoundError: No module named 'app.auth'`.

- [ ] **Step 3: Viết code**

`backend/app/auth/__init__.py`: file rỗng.

`backend/app/auth/errors.py`:
```python
_ERRORS: dict[str, tuple[int, str]] = {
    "invalid_request": (400, "Dữ liệu không hợp lệ."),
    "weak_password": (400, "Mật khẩu phải có ít nhất 8 ký tự."),
    "otp_invalid": (400, "Mã xác nhận không đúng."),
    "otp_expired": (400, "Mã xác nhận đã hết hạn. Hãy gửi lại mã mới."),
    "invalid_credentials": (401, "Email hoặc mật khẩu không đúng."),
    "invalid_token": (401, "Phiên đăng nhập không hợp lệ. Hãy đăng nhập lại."),
    "google_token_invalid": (401, "Không xác thực được tài khoản Google."),
    "email_not_verified": (403, "Email chưa được xác nhận. Mã xác nhận mới đã được gửi tới email của bạn."),
    "email_taken": (409, "Email này đã được đăng ký."),
    "rate_limited": (429, "Thao tác quá nhanh, vui lòng thử lại sau ít phút."),
    "otp_too_many_attempts": (429, "Nhập sai quá nhiều lần. Hãy gửi lại mã mới."),
    "mail_send_failed": (502, "Không gửi được email. Hãy thử gửi lại."),
    "service_unavailable": (503, "Dịch vụ tạm thời không khả dụng. Vui lòng thử lại sau."),
}


class AuthError(Exception):
    """Lỗi nghiệp vụ của API xác thực; route chuyển thành {"error": {...}}."""

    def __init__(self, code: str, retry_after: int | None = None) -> None:
        status, message = _ERRORS[code]
        if code == "rate_limited" and retry_after is not None:
            message = f"Thao tác quá nhanh, vui lòng thử lại sau {retry_after} giây."
        super().__init__(code)
        self.code = code
        self.status = status
        self.message = message
        self.retry_after = retry_after
```

`backend/app/auth/passwords.py`:
```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

# Cấu hình Argon2id theo khuyến nghị OWASP: m=19 MiB, t=2, p=1 (nhẹ RAM cho t3.small).
_hasher = PasswordHasher(time_cost=2, memory_cost=19_456, parallelism=1)
_dummy_hash: str | None = None


def configure_for_tests() -> None:
    """Tham số băm rất nhẹ để test chạy nhanh."""
    global _hasher, _dummy_hash
    _hasher = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1)
    _dummy_hash = None


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def burn_hash(password: str) -> None:
    """Tốn thời gian tương đương một lần xác minh, dùng khi email không tồn tại (chống dò theo thời gian)."""
    global _dummy_hash
    if _dummy_hash is None:
        _dummy_hash = _hasher.hash("dummy-password")
    verify_password(_dummy_hash, password)
```

`backend/app/auth/tokens.py`:
```python
import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

import jwt


class TokenError(Exception):
    pass


@dataclass(frozen=True)
class AccessClaims:
    user_id: uuid.UUID
    name: str


def create_access_token(user_id: uuid.UUID, name: str, secret: str, ttl_s: int, now: datetime) -> str:
    issued = int(now.timestamp())
    payload = {"sub": str(user_id), "name": name, "typ": "access", "iat": issued, "exp": issued + ttl_s}
    return jwt.encode(payload, secret, algorithm="HS256")


def decode_access_token(token: str, secret: str, now: datetime | None = None) -> AccessClaims:
    try:
        data = jwt.decode(
            token,
            secret,
            algorithms=["HS256"],
            options={"verify_exp": False, "verify_iat": False, "require": ["exp", "sub"]},
        )
    except jwt.InvalidTokenError as exc:
        raise TokenError("invalid token") from exc
    if data.get("typ") != "access":
        raise TokenError("wrong token type")
    current = (now or datetime.now(timezone.utc)).timestamp()
    if data["exp"] <= current:
        raise TokenError("token expired")
    try:
        user_id = uuid.UUID(data["sub"])
    except ValueError as exc:
        raise TokenError("bad subject") from exc
    return AccessClaims(user_id=user_id, name=str(data.get("name", "")))


def authenticate_header(header: str | None, secret: str, now: datetime | None = None) -> AccessClaims:
    if not header or not header.startswith("Bearer "):
        raise TokenError("missing bearer token")
    return decode_access_token(header[len("Bearer ") :].strip(), secret, now)


def hash_refresh_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def new_refresh_token() -> tuple[str, str]:
    """Trả về (token thô gửi cho app, bản băm lưu DB)."""
    raw = secrets.token_urlsafe(32)
    return raw, hash_refresh_token(raw)
```

- [ ] **Step 4: Dùng tham số băm nhẹ khi test.** Thêm vào đầu `backend/tests/conftest.py`, ngay dưới các import:

```python
from app.auth import passwords

passwords.configure_for_tests()
```

- [ ] **Step 5: Chạy test để thấy pass**

Run: `.venv/Scripts/python -m pytest tests/test_passwords.py tests/test_tokens.py tests/test_errors.py -v`
Expected: tất cả pass. Sau đó `.venv/Scripts/python -m pytest -q`: tất cả pass.

- [ ] **Step 6: Commit**

```bash
cd ..
git add backend/app/auth backend/tests/test_passwords.py backend/tests/test_tokens.py backend/tests/test_errors.py backend/tests/conftest.py
git commit -m "feat(backend): password hashing, JWT/refresh tokens, auth error table" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 4: Giới hạn tần suất (`ratelimit.py`)

**Files:**
- Create: `backend/app/auth/ratelimit.py`, `backend/tests/test_ratelimit.py`

- [ ] **Step 1: Viết test**

```python
from app.auth.ratelimit import SlidingWindowLimiter


class FakeClock:
    def __init__(self) -> None:
        self.t = 1000.0

    def __call__(self) -> float:
        return self.t


def test_not_blocked_below_limit():
    clock = FakeClock()
    limiter = SlidingWindowLimiter(limit=3, window_s=60, clock=clock)
    for _ in range(2):
        limiter.add("k")
    assert limiter.retry_after("k") == 0


def test_blocks_at_limit_with_retry_after():
    clock = FakeClock()
    limiter = SlidingWindowLimiter(limit=2, window_s=60, clock=clock)
    limiter.add("k")
    clock.t += 10
    limiter.add("k")
    clock.t += 5
    assert limiter.retry_after("k") == 45  # sự kiện cũ nhất hết hạn sau 60 - 15 giây


def test_unblocks_after_window():
    clock = FakeClock()
    limiter = SlidingWindowLimiter(limit=2, window_s=60, clock=clock)
    limiter.add("k")
    limiter.add("k")
    clock.t += 61
    assert limiter.retry_after("k") == 0


def test_keys_are_independent_and_clear_resets():
    clock = FakeClock()
    limiter = SlidingWindowLimiter(limit=1, window_s=60, clock=clock)
    limiter.add("a")
    assert limiter.retry_after("a") > 0
    assert limiter.retry_after("b") == 0
    limiter.clear("a")
    assert limiter.retry_after("a") == 0
```

- [ ] **Step 2: Chạy test để thấy fail**

Run: `cd backend && .venv/Scripts/python -m pytest tests/test_ratelimit.py -q`
Expected: FAIL với `ModuleNotFoundError: No module named 'app.auth.ratelimit'`.

- [ ] **Step 3: Viết `backend/app/auth/ratelimit.py`**

```python
import math
import time
from collections import deque
from collections.abc import Callable


class SlidingWindowLimiter:
    """Đếm sự kiện trong cửa sổ trượt, theo khoá. Nằm trong bộ nhớ nên mất khi restart."""

    def __init__(self, limit: int, window_s: float, clock: Callable[[], float] = time.monotonic) -> None:
        self._limit = limit
        self._window = window_s
        self._clock = clock
        self._events: dict[str, deque[float]] = {}

    def _live(self, key: str, now: float) -> deque[float] | None:
        events = self._events.get(key)
        if events is None:
            return None
        while events and events[0] <= now - self._window:
            events.popleft()
        if not events:
            del self._events[key]
            return None
        return events

    def retry_after(self, key: str) -> int:
        """0 nếu chưa bị chặn; ngược lại số giây phải chờ."""
        now = self._clock()
        events = self._live(key, now)
        if events is None or len(events) < self._limit:
            return 0
        oldest_that_must_expire = events[len(events) - self._limit]
        return max(1, math.ceil(oldest_that_must_expire + self._window - now))

    def add(self, key: str) -> None:
        self._events.setdefault(key, deque()).append(self._clock())

    def clear(self, key: str) -> None:
        self._events.pop(key, None)
```

- [ ] **Step 4: Chạy test để thấy pass**

Run: `.venv/Scripts/python -m pytest tests/test_ratelimit.py -v`
Expected: 4 test pass.

- [ ] **Step 5: Commit**

```bash
cd ..
git add backend/app/auth/ratelimit.py backend/tests/test_ratelimit.py
git commit -m "feat(backend): in-memory sliding window rate limiter" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 5: Mailer (`ConsoleMailer`, `ResendMailer`)

**Files:**
- Create: `backend/app/auth/mailer.py`, `backend/tests/test_mailer.py`

- [ ] **Step 1: Viết test**

```python
import json
import logging

import httpx
import pytest

from app.auth.mailer import ConsoleMailer, MailError, ResendMailer, build_mailer, render_otp_email
from app.config import Settings


def test_render_verify_email_puts_code_in_subject():
    subject, html, text = render_otp_email("123456", "Lan", "verify_email", ttl_minutes=10)
    assert subject == "Mã xác nhận VietCuE Voicebot: 123456"
    assert "123456" in html and "123456" in text
    assert "10 phút" in text and "Lan" in text


def test_render_reset_password_subject():
    subject, _, _ = render_otp_email("654321", "Lan", "reset_password")
    assert subject == "Mã đặt lại mật khẩu VietCuE Voicebot: 654321"


def test_render_escapes_display_name_in_html():
    _, html, _ = render_otp_email("123456", "<script>x</script>", "verify_email")
    assert "<script>" not in html and "&lt;script&gt;" in html


async def test_console_mailer_logs_code(caplog):
    caplog.set_level(logging.INFO, logger="voicebot")
    await ConsoleMailer().send_otp("lan@example.com", "Lan", "123456", "verify_email")
    record = json.loads(caplog.records[-1].getMessage())
    assert record["event"] == "otp_console" and record["code"] == "123456" and record["to"] == "lan@example.com"


def make_resend(handler) -> ResendMailer:
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return ResendMailer("re_key", "VietCuE <noreply@sonktx.io.vn>", client=client)


async def test_resend_mailer_posts_expected_request():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth"] = request.headers["authorization"]
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"id": "abc"})

    await make_resend(handler).send_otp("lan@example.com", "Lan", "123456", "verify_email")

    assert seen["url"] == "https://api.resend.com/emails"
    assert seen["auth"] == "Bearer re_key"
    assert seen["body"]["from"] == "VietCuE <noreply@sonktx.io.vn>"
    assert seen["body"]["to"] == ["lan@example.com"]
    assert "123456" in seen["body"]["subject"] and "123456" in seen["body"]["text"]


async def test_resend_mailer_raises_on_http_error():
    mailer = make_resend(lambda request: httpx.Response(422, json={"message": "bad"}))
    with pytest.raises(MailError, match="422"):
        await mailer.send_otp("lan@example.com", "Lan", "123456", "verify_email")


async def test_resend_mailer_raises_on_transport_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down")

    with pytest.raises(MailError):
        await make_resend(handler).send_otp("lan@example.com", "Lan", "123456", "verify_email")


def test_build_mailer_picks_implementation(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    assert isinstance(build_mailer(Settings()), ConsoleMailer)
    monkeypatch.setenv("MAILER", "resend")
    monkeypatch.setenv("RESEND_API_KEY", "re_key")
    assert isinstance(build_mailer(Settings()), ResendMailer)
```

- [ ] **Step 2: Chạy test để thấy fail**

Run: `cd backend && .venv/Scripts/python -m pytest tests/test_mailer.py -q`
Expected: FAIL với `ModuleNotFoundError: No module named 'app.auth.mailer'`.

- [ ] **Step 3: Viết `backend/app/auth/mailer.py`**

```python
import html as html_lib
from typing import Protocol

import httpx

from app.config import Settings
from app.logs import log_event

_SUBJECT_LABEL = {"verify_email": "xác nhận", "reset_password": "đặt lại mật khẩu"}
_BODY_LABEL = {"verify_email": "xác nhận email", "reset_password": "đặt lại mật khẩu"}


class MailError(Exception):
    pass


class Mailer(Protocol):
    async def send_otp(self, to_email: str, display_name: str, code: str, purpose: str) -> None: ...


def render_otp_email(
    code: str, display_name: str, purpose: str, ttl_minutes: int = 10
) -> tuple[str, str, str]:
    """Trả về (tiêu đề, html, văn bản thuần)."""
    subject = f"Mã {_SUBJECT_LABEL[purpose]} VietCuE Voicebot: {code}"
    action = _BODY_LABEL[purpose]
    text = (
        f"Xin chào {display_name},\n\n"
        f"Mã {action} của bạn là: {code}\n"
        f"Mã có hiệu lực trong {ttl_minutes} phút. Nếu bạn không yêu cầu, hãy bỏ qua email này.\n\n"
        "VietCuE Voicebot"
    )
    name = html_lib.escape(display_name)
    html = (
        '<div style="font-family:Arial,sans-serif;max-width:480px;margin:auto">'
        f"<p>Xin chào {name},</p>"
        f"<p>Mã {action} của bạn là:</p>"
        f'<p style="font-size:32px;letter-spacing:6px;font-weight:bold">{code}</p>'
        f"<p>Mã có hiệu lực trong {ttl_minutes} phút. Nếu bạn không yêu cầu, hãy bỏ qua email này.</p>"
        "<p>VietCuE Voicebot</p></div>"
    )
    return subject, html, text


class ConsoleMailer:
    """Chỉ dùng khi phát triển và test: in mã OTP ra log, không gửi email thật."""

    async def send_otp(self, to_email: str, display_name: str, code: str, purpose: str) -> None:
        log_event("otp_console", to=to_email, purpose=purpose, code=code)


class ResendMailer:
    URL = "https://api.resend.com/emails"

    def __init__(
        self, api_key: str, mail_from: str, client: httpx.AsyncClient | None = None, ttl_minutes: int = 10
    ) -> None:
        self._api_key = api_key
        self._from = mail_from
        self._client = client or httpx.AsyncClient()
        self._ttl_minutes = ttl_minutes

    async def send_otp(self, to_email: str, display_name: str, code: str, purpose: str) -> None:
        subject, html, text = render_otp_email(code, display_name, purpose, self._ttl_minutes)
        try:
            response = await self._client.post(
                self.URL,
                headers={"Authorization": f"Bearer {self._api_key}"},
                json={"from": self._from, "to": [to_email], "subject": subject, "html": html, "text": text},
                timeout=10.0,
            )
        except httpx.HTTPError as exc:
            raise MailError(f"transport error: {exc}") from exc
        if response.status_code >= 300:
            raise MailError(f"resend returned {response.status_code}: {response.text[:200]}")


def build_mailer(settings: Settings) -> Mailer:
    if settings.mailer == "resend":
        return ResendMailer(settings.resend_api_key, settings.mail_from, ttl_minutes=settings.otp_ttl_s // 60)
    return ConsoleMailer()
```

- [ ] **Step 4: Chạy test để thấy pass**

Run: `.venv/Scripts/python -m pytest tests/test_mailer.py -v`
Expected: tất cả pass.

- [ ] **Step 5: Commit**

```bash
cd ..
git add backend/app/auth/mailer.py backend/tests/test_mailer.py
git commit -m "feat(backend): OTP mailer with console and Resend implementations" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 6: OTP (`otp.py`) và helper test dùng chung

**Files:**
- Create: `backend/app/auth/otp.py`, `backend/tests/helpers.py`, `backend/tests/test_otp.py`

- [ ] **Step 1: Viết `backend/tests/helpers.py`** (dùng lại ở các task sau)

```python
from datetime import datetime, timedelta, timezone

from app.auth.passwords import hash_password
from app.config import Settings
from app.models import User

START = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)


class Clock:
    """Đồng hồ giả: gọi như hàm để lấy thời điểm hiện tại, advance() để tua."""

    def __init__(self, start: datetime = START) -> None:
        self.now = start

    def __call__(self) -> datetime:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)


def make_settings(**overrides) -> Settings:
    return Settings(gemini_api_key="k", **overrides)


async def create_user(
    session_factory,
    email: str = "user@example.com",
    *,
    name: str = "Lan",
    password: str | None = None,
    verified: bool = True,
    google_sub: str | None = None,
) -> User:
    async with session_factory() as session:
        user = User(
            email=email,
            display_name=name,
            password_hash=hash_password(password) if password else None,
            email_verified_at=START if verified else None,
            google_sub=google_sub,
        )
        session.add(user)
        await session.commit()
        return user
```

- [ ] **Step 2: Viết test `backend/tests/test_otp.py`**

```python
from datetime import timedelta

import pytest

from app.auth.otp import OtpError, generate_code, hash_code, issue_otp, verify_otp
from tests.helpers import START, create_user

SECRET = "test-secret-test-secret-test-secret-123456"
TTL, COOLDOWN, MAX_ATTEMPTS = 600, 60, 5


async def issue(session_factory, user, now=START, purpose="verify_email") -> str:
    async with session_factory() as s:
        code = await issue_otp(s, user.id, purpose, SECRET, now, TTL, COOLDOWN)
        await s.commit()
        return code


async def verify(session_factory, user, code, now=START, purpose="verify_email") -> None:
    async with session_factory() as s:
        await verify_otp(s, user.id, purpose, code, SECRET, now, MAX_ATTEMPTS)
        await s.commit()


async def expect_error(session_factory, user, code, expected, now=START) -> OtpError:
    with pytest.raises(OtpError) as exc:
        await verify(session_factory, user, code, now)
    assert exc.value.code == expected
    return exc.value


def wrong(code: str) -> str:
    return "000000" if code != "000000" else "111111"


def test_generated_code_is_six_digits():
    for _ in range(50):
        code = generate_code()
        assert len(code) == 6 and code.isdigit()


def test_hash_depends_on_user_purpose_and_code():
    import uuid

    user = uuid.uuid4()
    base = hash_code(SECRET, user, "verify_email", "123456")
    assert base == hash_code(SECRET, user, "verify_email", "123456")
    assert base != hash_code(SECRET, user, "reset_password", "123456")
    assert base != hash_code(SECRET, user, "verify_email", "654321")
    assert base != hash_code(SECRET, uuid.uuid4(), "verify_email", "123456")


async def test_issue_then_verify_succeeds_once(session_factory):
    user = await create_user(session_factory, verified=False)
    code = await issue(session_factory, user)
    await verify(session_factory, user, code)
    await expect_error(session_factory, user, code, "otp_invalid")  # đã dùng


async def test_wrong_code_is_invalid(session_factory):
    user = await create_user(session_factory, verified=False)
    code = await issue(session_factory, user)
    await expect_error(session_factory, user, wrong(code), "otp_invalid")
    await verify(session_factory, user, code)  # mã đúng vẫn dùng được sau 1 lần sai


async def test_too_many_wrong_attempts_lock_the_code(session_factory):
    user = await create_user(session_factory, verified=False)
    code = await issue(session_factory, user)
    for _ in range(MAX_ATTEMPTS):
        await expect_error(session_factory, user, wrong(code), "otp_invalid")
    await expect_error(session_factory, user, code, "otp_too_many_attempts")


async def test_expired_code(session_factory):
    user = await create_user(session_factory, verified=False)
    code = await issue(session_factory, user)
    await expect_error(session_factory, user, code, "otp_expired", now=START + timedelta(seconds=TTL))


async def test_no_active_code_is_invalid(session_factory):
    user = await create_user(session_factory, verified=False)
    await expect_error(session_factory, user, "123456", "otp_invalid")


async def test_cooldown_blocks_quick_resend(session_factory):
    user = await create_user(session_factory, verified=False)
    await issue(session_factory, user)
    with pytest.raises(OtpError) as exc:
        await issue(session_factory, user, now=START + timedelta(seconds=20))
    assert exc.value.code == "rate_limited" and exc.value.retry_after == 40


async def test_new_code_invalidates_old_one(session_factory):
    user = await create_user(session_factory, verified=False)
    old = await issue(session_factory, user)
    new = await issue(session_factory, user, now=START + timedelta(seconds=61))
    later = START + timedelta(seconds=62)
    if old != new:
        await expect_error(session_factory, user, old, "otp_invalid", now=later)
    await verify(session_factory, user, new, now=later)


async def test_purposes_are_separate(session_factory):
    user = await create_user(session_factory, verified=False)
    code = await issue(session_factory, user, purpose="verify_email")
    with pytest.raises(OtpError) as exc:
        await verify(session_factory, user, code, purpose="reset_password")
    assert exc.value.code == "otp_invalid"
```

- [ ] **Step 3: Chạy test để thấy fail**

Run: `cd backend && .venv/Scripts/python -m pytest tests/test_otp.py -q`
Expected: FAIL với `ModuleNotFoundError: No module named 'app.auth.otp'`.

- [ ] **Step 4: Viết `backend/app/auth/otp.py`**

```python
import hashlib
import hmac
import math
import secrets
import uuid
from datetime import datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import EmailOtp


class OtpError(Exception):
    def __init__(self, code: str, retry_after: int | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.retry_after = retry_after


def generate_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_code(secret: str, user_id: uuid.UUID, purpose: str, code: str) -> str:
    """HMAC-SHA256 với khoá suy ra từ JWT_SECRET; gắn với người dùng và mục đích."""
    key = hmac.new(secret.encode(), b"otp-key", hashlib.sha256).digest()
    return hmac.new(key, f"{user_id}:{purpose}:{code}".encode(), hashlib.sha256).hexdigest()


async def issue_otp(
    session: AsyncSession,
    user_id: uuid.UUID,
    purpose: str,
    secret: str,
    now: datetime,
    ttl_s: int,
    cooldown_s: int,
) -> str:
    """Tạo mã mới (vô hiệu mã cũ cùng mục đích). Người gọi chịu trách nhiệm commit."""
    last = (
        await session.execute(
            select(EmailOtp.created_at)
            .where(EmailOtp.user_id == user_id, EmailOtp.purpose == purpose)
            .order_by(EmailOtp.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if last is not None:
        elapsed = (now - last).total_seconds()
        if elapsed < cooldown_s:
            raise OtpError("rate_limited", retry_after=math.ceil(cooldown_s - elapsed))
    await session.execute(
        update(EmailOtp)
        .where(EmailOtp.user_id == user_id, EmailOtp.purpose == purpose, EmailOtp.consumed_at.is_(None))
        .values(consumed_at=now)
    )
    code = generate_code()
    session.add(
        EmailOtp(
            user_id=user_id,
            purpose=purpose,
            code_hash=hash_code(secret, user_id, purpose, code),
            expires_at=now + timedelta(seconds=ttl_s),
            created_at=now,
        )
    )
    await session.flush()
    return code


async def verify_otp(
    session: AsyncSession,
    user_id: uuid.UUID,
    purpose: str,
    code: str,
    secret: str,
    now: datetime,
    max_attempts: int,
) -> None:
    """Đánh dấu mã đã dùng nếu đúng (người gọi commit). Lần nhập sai được commit ngay để đếm."""
    otp = (
        await session.execute(
            select(EmailOtp)
            .where(EmailOtp.user_id == user_id, EmailOtp.purpose == purpose, EmailOtp.consumed_at.is_(None))
            .order_by(EmailOtp.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if otp is None:
        raise OtpError("otp_invalid")
    if otp.attempts >= max_attempts:
        raise OtpError("otp_too_many_attempts")
    if otp.expires_at <= now:
        raise OtpError("otp_expired")
    if not hmac.compare_digest(otp.code_hash, hash_code(secret, user_id, purpose, code)):
        otp.attempts += 1
        await session.commit()
        raise OtpError("otp_invalid")
    otp.consumed_at = now
```

- [ ] **Step 5: Chạy test để thấy pass**

Run: `.venv/Scripts/python -m pytest tests/test_otp.py -v`
Expected: tất cả pass.

- [ ] **Step 6: Commit**

```bash
cd ..
git add backend/app/auth/otp.py backend/tests/helpers.py backend/tests/test_otp.py
git commit -m "feat(backend): OTP issue/verify with hashing, cooldown and attempt limits" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 7: Xác minh ID token Google (`google.py`)

**Files:**
- Create: `backend/app/auth/google.py`, `backend/tests/test_google.py`

- [ ] **Step 1: Viết test**

```python
import pytest

from app.auth import google
from app.auth.google import (
    GoogleIdentity,
    GoogleIdTokenVerifier,
    GoogleNotConfigured,
    GoogleTokenError,
    UnconfiguredGoogleVerifier,
    build_google_verifier,
    identity_from_claims,
)
from app.config import Settings


def test_identity_from_claims():
    ident = identity_from_claims(
        {"sub": "g-1", "email": "Lan@Example.com", "name": "Lan", "email_verified": True}
    )
    assert ident == GoogleIdentity("g-1", "Lan@Example.com", "Lan", True)


def test_identity_requires_sub_and_email():
    with pytest.raises(GoogleTokenError):
        identity_from_claims({"email": "a@example.com"})
    with pytest.raises(GoogleTokenError):
        identity_from_claims({"sub": "g-1"})


def test_identity_defaults_unverified_and_no_name():
    ident = identity_from_claims({"sub": "g-1", "email": "a@example.com"})
    assert ident.email_verified is False and ident.name is None


async def test_verifier_passes_audience_and_returns_identity(monkeypatch):
    seen = {}

    def fake_verify(token, request, audience):
        seen.update(token=token, audience=audience)
        return {"sub": "g-9", "email": "a@example.com", "email_verified": True}

    monkeypatch.setattr(google.id_token, "verify_oauth2_token", fake_verify)

    ident = await GoogleIdTokenVerifier("client-id.apps.googleusercontent.com").verify("tok")

    assert seen == {"token": "tok", "audience": "client-id.apps.googleusercontent.com"}
    assert ident.sub == "g-9"


async def test_verifier_wraps_invalid_token_errors(monkeypatch):
    def fake_verify(token, request, audience):
        raise ValueError("Token expired")

    monkeypatch.setattr(google.id_token, "verify_oauth2_token", fake_verify)
    with pytest.raises(GoogleTokenError, match="expired"):
        await GoogleIdTokenVerifier("cid").verify("tok")


async def test_unconfigured_verifier_raises():
    with pytest.raises(GoogleNotConfigured):
        await UnconfiguredGoogleVerifier().verify("tok")


def test_build_google_verifier(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    assert isinstance(build_google_verifier(Settings()), UnconfiguredGoogleVerifier)
    monkeypatch.setenv("GOOGLE_WEB_CLIENT_ID", "cid")
    assert isinstance(build_google_verifier(Settings()), GoogleIdTokenVerifier)
```

- [ ] **Step 2: Chạy test để thấy fail**

Run: `cd backend && .venv/Scripts/python -m pytest tests/test_google.py -q`
Expected: FAIL với `ModuleNotFoundError: No module named 'app.auth.google'`.

- [ ] **Step 3: Viết `backend/app/auth/google.py`**

```python
import asyncio
from dataclasses import dataclass
from typing import Protocol

from google.auth.exceptions import GoogleAuthError
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token

from app.config import Settings


class GoogleTokenError(Exception):
    pass


class GoogleNotConfigured(Exception):
    pass


@dataclass(frozen=True)
class GoogleIdentity:
    sub: str
    email: str
    name: str | None
    email_verified: bool


class GoogleVerifier(Protocol):
    async def verify(self, token: str) -> GoogleIdentity: ...


def identity_from_claims(claims: dict) -> GoogleIdentity:
    sub, email = claims.get("sub"), claims.get("email")
    if not sub or not email:
        raise GoogleTokenError("missing sub or email claim")
    return GoogleIdentity(
        sub=str(sub),
        email=str(email),
        name=claims.get("name"),
        email_verified=bool(claims.get("email_verified")),
    )


class GoogleIdTokenVerifier:
    """Kiểm tra chữ ký, iss, exp và aud của ID token bằng chứng chỉ công khai của Google."""

    def __init__(self, client_id: str) -> None:
        self._client_id = client_id

    async def verify(self, token: str) -> GoogleIdentity:
        try:
            claims = await asyncio.to_thread(
                id_token.verify_oauth2_token, token, google_requests.Request(), self._client_id
            )
        except (ValueError, GoogleAuthError) as exc:
            raise GoogleTokenError(str(exc)) from exc
        return identity_from_claims(claims)


class UnconfiguredGoogleVerifier:
    async def verify(self, token: str) -> GoogleIdentity:
        raise GoogleNotConfigured("GOOGLE_WEB_CLIENT_ID is not set")


def build_google_verifier(settings: Settings) -> GoogleVerifier:
    if settings.google_web_client_id:
        return GoogleIdTokenVerifier(settings.google_web_client_id)
    return UnconfiguredGoogleVerifier()
```

- [ ] **Step 4: Chạy test để thấy pass**

Run: `.venv/Scripts/python -m pytest tests/test_google.py -v`
Expected: tất cả pass.

- [ ] **Step 5: Commit**

```bash
cd ..
git add backend/app/auth/google.py backend/tests/test_google.py
git commit -m "feat(backend): Google ID token verifier" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 8: `AuthService`

**Files:**
- Create: `backend/app/auth/service.py`, `backend/tests/test_auth_service.py`
- Modify: `backend/tests/fakes.py` (thêm `FakeMailer`, `FakeGoogle`)

- [ ] **Step 1: Thêm vào cuối `backend/tests/fakes.py`**

```python
from app.auth.google import GoogleIdentity  # noqa: E402
from app.auth.mailer import MailError  # noqa: E402


class FakeMailer:
    def __init__(self) -> None:
        self.sent: list[dict] = []
        self.fail = False

    async def send_otp(self, to_email: str, display_name: str, code: str, purpose: str) -> None:
        if self.fail:
            raise MailError("boom")
        self.sent.append({"to": to_email, "name": display_name, "code": code, "purpose": purpose})

    @property
    def last_code(self) -> str:
        return self.sent[-1]["code"]


class FakeGoogle:
    def __init__(self, identity: GoogleIdentity | None = None, error: Exception | None = None) -> None:
        self.identity = identity
        self.error = error

    async def verify(self, token: str) -> GoogleIdentity:
        if self.error:
            raise self.error
        assert self.identity is not None
        return self.identity
```

- [ ] **Step 2: Viết test `backend/tests/test_auth_service.py`**

```python
import uuid

import pytest
from sqlalchemy import select

from app.auth.errors import AuthError
from app.auth.google import GoogleIdentity, GoogleNotConfigured, GoogleTokenError
from app.auth.service import AuthService
from app.auth.tokens import decode_access_token
from app.models import User
from tests.fakes import FakeGoogle, FakeMailer
from tests.helpers import Clock, make_settings

EMAIL = "lan@example.com"
PASSWORD = "mat-khau-1"
IP = "1.1.1.1"


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def mailer():
    return FakeMailer()


@pytest.fixture
def google():
    return FakeGoogle(GoogleIdentity("g-1", EMAIL, "Lan Google", True))


def build(session_factory, mailer, google, clock, **overrides) -> AuthService:
    return AuthService(make_settings(**overrides), session_factory, mailer, google, clock=clock)


@pytest.fixture
def service(session_factory, mailer, google, clock):
    return build(session_factory, mailer, google, clock)


async def error_of(coro) -> AuthError:
    with pytest.raises(AuthError) as exc:
        await coro
    return exc.value


async def register_and_verify(service, mailer, email=EMAIL) -> dict:
    await service.register(email, PASSWORD, "Lan", ip=IP)
    return await service.verify_email(email, mailer.last_code)


async def get_user(session_factory, email=EMAIL) -> User:
    async with session_factory() as s:
        return (await s.execute(select(User).where(User.email == email))).scalar_one()


# ---------- đăng ký và xác nhận email ----------


async def test_register_then_verify_logs_user_in(service, mailer, session_factory, clock):
    await service.register(" Lan@Example.com ", PASSWORD, "Lan", ip=IP)
    assert mailer.sent[0]["to"] == EMAIL and mailer.sent[0]["purpose"] == "verify_email"
    assert len(mailer.last_code) == 6

    payload = await service.verify_email(EMAIL, mailer.last_code)

    assert payload["user"]["email"] == EMAIL and payload["user"]["display_name"] == "Lan"
    assert payload["expires_in"] == 900 and payload["refresh_token"]
    claims = decode_access_token(payload["access_token"], make_settings().jwt_secret, now=clock.now)
    assert str(claims.user_id) == payload["user"]["id"]
    user = await get_user(session_factory)
    assert user.email_verified_at is not None and user.password_hash != PASSWORD


async def test_verify_with_wrong_code(service, mailer):
    await service.register(EMAIL, PASSWORD, "Lan", ip=IP)
    wrong = "000000" if mailer.last_code != "000000" else "111111"
    err = await error_of(service.verify_email(EMAIL, wrong))
    assert (err.code, err.status) == ("otp_invalid", 400)


async def test_verify_unknown_email_is_invalid_otp(service):
    assert (await error_of(service.verify_email("nobody@example.com", "123456"))).code == "otp_invalid"


async def test_register_validates_input(service):
    assert (await error_of(service.register(EMAIL, "ngan", "Lan", ip=IP))).code == "weak_password"
    assert (await error_of(service.register(EMAIL, PASSWORD, "   ", ip=IP))).code == "invalid_request"
    assert (await error_of(service.register(EMAIL, PASSWORD, "x" * 61, ip=IP))).code == "invalid_request"


async def test_register_existing_verified_email_conflicts(service, mailer):
    await register_and_verify(service, mailer)
    err = await error_of(service.register(EMAIL, PASSWORD, "Lan", ip="2.2.2.2"))
    assert (err.code, err.status) == ("email_taken", 409)


async def test_register_unverified_again_replaces_password_and_old_code(service, mailer, clock):
    await service.register(EMAIL, "mat-khau-cu-1", "Lan", ip=IP)
    old = mailer.last_code
    clock.advance(61)
    await service.register(EMAIL, "mat-khau-moi-1", "Lan Moi", ip=IP)
    new = mailer.last_code
    assert len(mailer.sent) == 2
    if old != new:
        assert (await error_of(service.verify_email(EMAIL, old))).code == "otp_invalid"
    payload = await service.verify_email(EMAIL, new)
    assert payload["user"]["display_name"] == "Lan Moi"
    assert (await error_of(service.login(EMAIL, "mat-khau-cu-1", ip=IP))).code == "invalid_credentials"
    await service.login(EMAIL, "mat-khau-moi-1", ip=IP)


async def test_register_twice_quickly_hits_cooldown(service):
    await service.register(EMAIL, PASSWORD, "Lan", ip=IP)
    err = await error_of(service.register(EMAIL, PASSWORD, "Lan", ip=IP))
    assert err.code == "rate_limited" and 0 < err.retry_after <= 60


async def test_mail_failure_keeps_account_and_allows_resend(service, mailer, clock, session_factory):
    mailer.fail = True
    err = await error_of(service.register(EMAIL, PASSWORD, "Lan", ip=IP))
    assert (err.code, err.status) == ("mail_send_failed", 502)
    assert (await get_user(session_factory)).email == EMAIL
    mailer.fail = False
    clock.advance(61)
    await service.resend_otp(EMAIL, "verify_email", ip=IP)
    await service.verify_email(EMAIL, mailer.last_code)


async def test_mail_quota_per_ip(session_factory, mailer, google, clock):
    service = build(session_factory, mailer, google, clock, mail_send_limit=2)
    await service.register("a@example.com", PASSWORD, "A", ip="7.7.7.7")
    await service.register("b@example.com", PASSWORD, "B", ip="7.7.7.7")
    err = await error_of(service.register("c@example.com", PASSWORD, "C", ip="7.7.7.7"))
    assert err.code == "rate_limited"
    await service.register("c@example.com", PASSWORD, "C", ip="8.8.8.8")


async def test_resend_otp_cooldown_and_silent_for_unknown(service, mailer, clock):
    await service.register(EMAIL, PASSWORD, "Lan", ip=IP)
    err = await error_of(service.resend_otp(EMAIL, "verify_email", ip=IP))
    assert err.code == "rate_limited" and 0 < err.retry_after <= 60
    clock.advance(61)
    await service.resend_otp(EMAIL, "verify_email", ip=IP)
    assert len(mailer.sent) == 2
    await service.resend_otp("nobody@example.com", "verify_email", ip=IP)  # không lỗi, không gửi
    assert len(mailer.sent) == 2


# ---------- đăng nhập ----------


async def test_login_success_and_failures(service, mailer):
    await register_and_verify(service, mailer)
    payload = await service.login(EMAIL, PASSWORD, ip=IP)
    assert payload["refresh_token"] and payload["user"]["email"] == EMAIL
    for email, password in ((EMAIL, "sai-mat-khau"), ("nobody@example.com", PASSWORD)):
        err = await error_of(service.login(email, password, ip=IP))
        assert (err.code, err.status) == ("invalid_credentials", 401)


async def test_login_blocks_after_repeated_failures(session_factory, mailer, google, clock):
    service = build(session_factory, mailer, google, clock, login_fail_limit=3)
    await register_and_verify(service, mailer)
    for _ in range(3):
        assert (await error_of(service.login(EMAIL, "sai-mat-khau", ip="4.4.4.4"))).code == "invalid_credentials"
    err = await error_of(service.login(EMAIL, PASSWORD, ip="4.4.4.4"))  # đúng mật khẩu nhưng đang bị chặn
    assert err.code == "rate_limited" and err.retry_after > 0
    await service.login(EMAIL, PASSWORD, ip="5.5.5.5")  # IP khác không bị chặn


async def test_login_unverified_sends_new_otp_and_returns_403(service, mailer, clock):
    await service.register(EMAIL, PASSWORD, "Lan", ip=IP)
    clock.advance(61)
    err = await error_of(service.login(EMAIL, PASSWORD, ip=IP))
    assert (err.code, err.status) == ("email_not_verified", 403)
    assert len(mailer.sent) == 2
    await service.verify_email(EMAIL, mailer.last_code)


async def test_login_for_google_only_account_fails_with_password(service, session_factory):
    await service.google_login("tok")
    err = await error_of(service.login(EMAIL, PASSWORD, ip=IP))
    assert err.code == "invalid_credentials"


# ---------- refresh và đăng xuất ----------


async def test_refresh_rotates_token(service, mailer):
    first = await register_and_verify(service, mailer)
    second = await service.refresh(first["refresh_token"])
    assert second["refresh_token"] != first["refresh_token"] and second["access_token"]
    await service.refresh(second["refresh_token"])


async def test_reusing_rotated_refresh_token_revokes_everything(service, mailer):
    first = await register_and_verify(service, mailer)
    second = await service.refresh(first["refresh_token"])
    assert (await error_of(service.refresh(first["refresh_token"]))).code == "invalid_token"
    assert (await error_of(service.refresh(second["refresh_token"]))).code == "invalid_token"


async def test_refresh_rejects_unknown_and_expired(service, mailer, clock):
    assert (await error_of(service.refresh("khong-ton-tai"))).code == "invalid_token"
    first = await register_and_verify(service, mailer)
    clock.advance(31 * 24 * 3600)
    assert (await error_of(service.refresh(first["refresh_token"]))).code == "invalid_token"


async def test_logout_revokes_refresh_token(service, mailer):
    first = await register_and_verify(service, mailer)
    await service.logout(first["refresh_token"])
    assert (await error_of(service.refresh(first["refresh_token"]))).code == "invalid_token"
    await service.logout(first["refresh_token"])  # lặp lại không lỗi
    await service.logout("khong-ton-tai")


# ---------- quên và đặt lại mật khẩu ----------


async def test_forgot_password_is_silent_for_unknown_and_unverified(service, mailer):
    await service.forgot_password("nobody@example.com", ip=IP)
    assert mailer.sent == []
    await service.register(EMAIL, PASSWORD, "Lan", ip=IP)  # chưa xác minh
    mailer.sent.clear()
    await service.forgot_password(EMAIL, ip=IP)
    assert mailer.sent == []


async def test_reset_password_flow(service, mailer, clock):
    first = await register_and_verify(service, mailer)
    clock.advance(61)
    await service.forgot_password(EMAIL, ip=IP)
    assert mailer.sent[-1]["purpose"] == "reset_password"

    await service.reset_password(EMAIL, mailer.last_code, "mat-khau-moi-1")

    assert (await error_of(service.login(EMAIL, PASSWORD, ip=IP))).code == "invalid_credentials"
    await service.login(EMAIL, "mat-khau-moi-1", ip=IP)
    assert (await error_of(service.refresh(first["refresh_token"]))).code == "invalid_token"


async def test_reset_password_rejects_wrong_code_and_weak_password(service, mailer, clock):
    await register_and_verify(service, mailer)
    clock.advance(61)
    await service.forgot_password(EMAIL, ip=IP)
    code = mailer.last_code
    wrong = "000000" if code != "000000" else "111111"
    assert (await error_of(service.reset_password(EMAIL, wrong, "mat-khau-moi-1"))).code == "otp_invalid"
    assert (await error_of(service.reset_password(EMAIL, code, "ngan"))).code == "weak_password"
    await service.reset_password(EMAIL, code, "mat-khau-moi-1")


# ---------- Google ----------


async def test_google_creates_verified_user(service, session_factory):
    payload = await service.google_login("tok")
    assert payload["user"]["email"] == EMAIL and payload["user"]["display_name"] == "Lan Google"
    user = await get_user(session_factory)
    assert user.google_sub == "g-1" and user.password_hash is None and user.email_verified_at is not None
    again = await service.google_login("tok")
    assert again["user"]["id"] == payload["user"]["id"]


async def test_google_links_existing_verified_account(service, mailer, session_factory):
    registered = await register_and_verify(service, mailer)
    payload = await service.google_login("tok")
    assert payload["user"]["id"] == registered["user"]["id"]
    user = await get_user(session_factory)
    assert user.google_sub == "g-1" and user.password_hash is not None


async def test_google_link_clears_password_of_unverified_account(service, session_factory):
    await service.register(EMAIL, "mat-khau-ke-tan-cong", "Attacker", ip=IP)  # đăng ký trước bằng email của nạn nhân
    await service.google_login("tok")
    user = await get_user(session_factory)
    assert user.password_hash is None and user.email_verified_at is not None and user.google_sub == "g-1"
    err = await error_of(service.login(EMAIL, "mat-khau-ke-tan-cong", ip=IP))
    assert err.code == "invalid_credentials"


async def test_google_rejects_bad_tokens(service, google):
    google.identity = GoogleIdentity("g-2", "x@example.com", None, False)
    assert (await error_of(service.google_login("tok"))).code == "google_token_invalid"
    google.error = GoogleTokenError("bad")
    assert (await error_of(service.google_login("tok"))).code == "google_token_invalid"
    google.error = GoogleNotConfigured()
    err = await error_of(service.google_login("tok"))
    assert (err.code, err.status) == ("service_unavailable", 503)


# ---------- hồ sơ ----------


async def test_get_user(service, mailer):
    payload = await register_and_verify(service, mailer)
    user = await service.get_user(uuid.UUID(payload["user"]["id"]))
    assert user == {"id": payload["user"]["id"], "email": EMAIL, "display_name": "Lan"}
    assert (await error_of(service.get_user(uuid.uuid4()))).code == "invalid_token"
```

- [ ] **Step 3: Chạy test để thấy fail**

Run: `cd backend && .venv/Scripts/python -m pytest tests/test_auth_service.py -q`
Expected: FAIL với `ModuleNotFoundError: No module named 'app.auth.service'`.

- [ ] **Step 4: Viết `backend/app/auth/service.py`**

```python
import asyncio
import uuid
from collections.abc import Callable
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.auth.errors import AuthError
from app.auth.google import GoogleNotConfigured, GoogleTokenError, GoogleVerifier
from app.auth.mailer import MailError, Mailer
from app.auth.otp import OtpError, issue_otp, verify_otp
from app.auth.passwords import burn_hash, hash_password, verify_password
from app.auth.ratelimit import SlidingWindowLimiter
from app.auth.tokens import create_access_token, hash_refresh_token, new_refresh_token
from app.config import Settings
from app.logs import log_event
from app.models import RefreshToken, User

MIN_PASSWORD_LENGTH = 8
MAX_NAME_LENGTH = 60
PURPOSES = ("verify_email", "reset_password")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _user_payload(user: User) -> dict:
    return {"id": str(user.id), "email": user.email, "display_name": user.display_name}


class AuthService:
    def __init__(
        self,
        settings: Settings,
        session_factory: async_sessionmaker[AsyncSession],
        mailer: Mailer,
        google: GoogleVerifier,
        clock: Callable[[], datetime] = _utcnow,
    ) -> None:
        self._s = settings
        self._sf = session_factory
        self._mailer = mailer
        self._google = google
        self._clock = clock
        self._login_limiter = SlidingWindowLimiter(settings.login_fail_limit, settings.login_fail_window_s)
        self._mail_limiter = SlidingWindowLimiter(settings.mail_send_limit, settings.mail_send_window_s)

    # ---------- đăng ký, xác nhận email ----------

    async def register(self, email: str, password: str, display_name: str, ip: str) -> None:
        email = email.strip().lower()
        name = display_name.strip()
        if not 1 <= len(name) <= MAX_NAME_LENGTH:
            raise AuthError("invalid_request")
        if len(password) < MIN_PASSWORD_LENGTH:
            raise AuthError("weak_password")
        self._consume_mail_quota(ip)
        password_hash = await asyncio.to_thread(hash_password, password)
        now = self._clock()
        async with self._sf() as session:
            user = await self._user_by_email(session, email)
            if user is not None and user.email_verified_at is not None:
                raise AuthError("email_taken")
            if user is None:
                user = User(email=email, display_name=name, password_hash=password_hash)
                session.add(user)
                await session.flush()
            else:
                user.password_hash = password_hash
                user.display_name = name
            code = await self._issue_otp(session, user.id, "verify_email", now)
            await session.commit()
        await self._send(email, name, code, "verify_email")

    async def verify_email(self, email: str, code: str) -> dict:
        email = email.strip().lower()
        now = self._clock()
        async with self._sf() as session:
            user = await self._user_by_email(session, email)
            if user is None:
                raise AuthError("otp_invalid")
            await self._verify_otp(session, user.id, "verify_email", code, now)
            if user.email_verified_at is None:
                user.email_verified_at = now
            payload, _ = await self._issue_tokens(session, user, now)
            await session.commit()
        return payload

    async def resend_otp(self, email: str, purpose: str, ip: str) -> None:
        if purpose not in PURPOSES:
            raise AuthError("invalid_request")
        email = email.strip().lower()
        self._consume_mail_quota(ip)
        now = self._clock()
        async with self._sf() as session:
            user = await self._user_by_email(session, email)
            if user is None:
                return
            verified = user.email_verified_at is not None
            if (purpose == "verify_email") == verified:  # không còn gì để xác nhận / chưa thể đặt lại
                return
            code = await self._issue_otp(session, user.id, purpose, now)
            await session.commit()
            name = user.display_name
        await self._send(email, name, code, purpose)

    # ---------- đăng nhập, token ----------

    async def login(self, email: str, password: str, ip: str) -> dict:
        email = email.strip().lower()
        key = f"{ip}|{email}"
        retry_after = self._login_limiter.retry_after(key)
        if retry_after:
            raise AuthError("rate_limited", retry_after)
        async with self._sf() as session:
            user = await self._user_by_email(session, email)
            if user is not None and user.password_hash:
                ok = await asyncio.to_thread(verify_password, user.password_hash, password)
            else:
                await asyncio.to_thread(burn_hash, password)
                ok = False
            if not ok or user is None:
                self._login_limiter.add(key)
                raise AuthError("invalid_credentials")
            now = self._clock()
            if user.email_verified_at is None:
                try:
                    code = await self._issue_otp(session, user.id, "verify_email", now)
                except AuthError:  # đang trong thời gian chờ gửi lại: giữ mã cũ
                    code = None
                if code is not None:
                    await session.commit()
                    await self._send(email, user.display_name, code, "verify_email", swallow=True)
                raise AuthError("email_not_verified")
            self._login_limiter.clear(key)
            payload, _ = await self._issue_tokens(session, user, now)
            await session.commit()
        return payload

    async def refresh(self, refresh_token: str) -> dict:
        now = self._clock()
        async with self._sf() as session:
            token = (
                await session.execute(
                    select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(refresh_token))
                )
            ).scalar_one_or_none()
            if token is None:
                raise AuthError("invalid_token")
            if token.revoked_at is not None:
                # Token đã xoay vòng bị dùng lại: coi như bị lộ, thu hồi mọi phiên của người này.
                await session.execute(
                    update(RefreshToken)
                    .where(RefreshToken.user_id == token.user_id, RefreshToken.revoked_at.is_(None))
                    .values(revoked_at=now)
                )
                await session.commit()
                log_event("refresh_reuse_detected", user_id=str(token.user_id))
                raise AuthError("invalid_token")
            if token.expires_at <= now:
                raise AuthError("invalid_token")
            user = await session.get(User, token.user_id)
            if user is None:
                raise AuthError("invalid_token")
            payload, new_token = await self._issue_tokens(session, user, now)
            token.revoked_at = now
            token.replaced_by = new_token.id
            await session.commit()
        return payload

    async def logout(self, refresh_token: str) -> None:
        now = self._clock()
        async with self._sf() as session:
            token = (
                await session.execute(
                    select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(refresh_token))
                )
            ).scalar_one_or_none()
            if token is not None and token.revoked_at is None:
                token.revoked_at = now
                await session.commit()

    # ---------- quên mật khẩu ----------

    async def forgot_password(self, email: str, ip: str) -> None:
        email = email.strip().lower()
        self._consume_mail_quota(ip)
        now = self._clock()
        async with self._sf() as session:
            user = await self._user_by_email(session, email)
            if user is None or user.email_verified_at is None:
                return
            try:
                code = await self._issue_otp(session, user.id, "reset_password", now)
            except AuthError:
                return
            await session.commit()
            name = user.display_name
        await self._send(email, name, code, "reset_password", swallow=True)

    async def reset_password(self, email: str, code: str, new_password: str) -> None:
        email = email.strip().lower()
        if len(new_password) < MIN_PASSWORD_LENGTH:
            raise AuthError("weak_password")
        now = self._clock()
        async with self._sf() as session:
            user = await self._user_by_email(session, email)
            if user is None:
                raise AuthError("otp_invalid")
            await self._verify_otp(session, user.id, "reset_password", code, now)
            user.password_hash = await asyncio.to_thread(hash_password, new_password)
            await session.execute(
                update(RefreshToken)
                .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
                .values(revoked_at=now)
            )
            await session.commit()

    # ---------- Google ----------

    async def google_login(self, id_token: str) -> dict:
        try:
            identity = await self._google.verify(id_token)
        except GoogleNotConfigured as exc:
            raise AuthError("service_unavailable") from exc
        except GoogleTokenError as exc:
            raise AuthError("google_token_invalid") from exc
        if not identity.email_verified:
            raise AuthError("google_token_invalid")
        email = identity.email.strip().lower()
        now = self._clock()
        async with self._sf() as session:
            user = (await session.execute(select(User).where(User.google_sub == identity.sub))).scalar_one_or_none()
            if user is None:
                user = await self._user_by_email(session, email)
                if user is not None:
                    if user.google_sub and user.google_sub != identity.sub:
                        raise AuthError("google_token_invalid")
                    user.google_sub = identity.sub
                    if user.email_verified_at is None:
                        # Chống chiếm tài khoản: người đăng ký trước bằng email này chưa chứng minh sở hữu,
                        # nên bỏ mật khẩu họ đã đặt.
                        user.email_verified_at = now
                        user.password_hash = None
                else:
                    name = (identity.name or email.split("@")[0]).strip()[:MAX_NAME_LENGTH] or "Người dùng"
                    user = User(email=email, display_name=name, google_sub=identity.sub, email_verified_at=now)
                    session.add(user)
                    await session.flush()
            payload, _ = await self._issue_tokens(session, user, now)
            await session.commit()
        return payload

    # ---------- hồ sơ ----------

    async def get_user(self, user_id: uuid.UUID) -> dict:
        async with self._sf() as session:
            user = await session.get(User, user_id)
            if user is None:
                raise AuthError("invalid_token")
            return _user_payload(user)

    # ---------- nội bộ ----------

    def _consume_mail_quota(self, ip: str) -> None:
        retry_after = self._mail_limiter.retry_after(ip)
        if retry_after:
            raise AuthError("rate_limited", retry_after)
        self._mail_limiter.add(ip)

    @staticmethod
    async def _user_by_email(session: AsyncSession, email: str) -> User | None:
        return (await session.execute(select(User).where(User.email == email))).scalar_one_or_none()

    async def _issue_otp(self, session: AsyncSession, user_id: uuid.UUID, purpose: str, now: datetime) -> str:
        try:
            return await issue_otp(
                session,
                user_id,
                purpose,
                self._s.jwt_secret,
                now,
                self._s.otp_ttl_s,
                self._s.otp_resend_cooldown_s,
            )
        except OtpError as exc:
            raise AuthError(exc.code, exc.retry_after) from exc

    async def _verify_otp(
        self, session: AsyncSession, user_id: uuid.UUID, purpose: str, code: str, now: datetime
    ) -> None:
        try:
            await verify_otp(
                session, user_id, purpose, code.strip(), self._s.jwt_secret, now, self._s.otp_max_attempts
            )
        except OtpError as exc:
            raise AuthError(exc.code, exc.retry_after) from exc

    async def _issue_tokens(self, session: AsyncSession, user: User, now: datetime) -> tuple[dict, RefreshToken]:
        raw, hashed = new_refresh_token()
        token = RefreshToken(
            user_id=user.id,
            token_hash=hashed,
            expires_at=now + timedelta(days=self._s.refresh_token_ttl_days),
            created_at=now,
        )
        session.add(token)
        await session.flush()
        access = create_access_token(user.id, user.display_name, self._s.jwt_secret, self._s.access_token_ttl_s, now)
        payload = {
            "access_token": access,
            "refresh_token": raw,
            "expires_in": self._s.access_token_ttl_s,
            "user": _user_payload(user),
        }
        return payload, token

    async def _send(self, email: str, name: str, code: str, purpose: str, swallow: bool = False) -> None:
        try:
            await self._mailer.send_otp(email, name, code, purpose)
        except MailError as exc:
            log_event("mail_failed", purpose=purpose, error=str(exc))
            if not swallow:
                raise AuthError("mail_send_failed") from exc
```

- [ ] **Step 5: Chạy test để thấy pass**

Run: `.venv/Scripts/python -m pytest tests/test_auth_service.py -v`
Expected: tất cả pass. Nếu một test fail, **dừng và báo** tên test cùng traceback; không sửa test.

- [ ] **Step 6: Chạy toàn bộ test**

Run: `.venv/Scripts/python -m pytest -q`
Expected: tất cả pass.

- [ ] **Step 7: Commit**

```bash
cd ..
git add backend/app/auth/service.py backend/tests/fakes.py backend/tests/test_auth_service.py
git commit -m "feat(backend): AuthService (register, OTP verify, login, refresh, reset, Google)" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 9: Route, xử lý lỗi và WebSocket dùng JWT

**Files:**
- Create: `backend/app/auth/routes.py`, `backend/tests/test_auth_routes.py`
- Modify (ghi đè): `backend/app/main.py`, `backend/tests/test_main.py`
- Modify: `backend/app/config.py` (bỏ `app_token`), `backend/tests/test_config.py`

- [ ] **Step 1: Viết test route `backend/tests/test_auth_routes.py`**

```python
from datetime import datetime, timezone

import httpx
import pytest
from sqlalchemy.ext.asyncio import create_async_engine

from app.auth.google import GoogleIdentity
from app.auth.service import AuthService
from app.db import make_session_factory
from app.main import create_app
from tests.fakes import FakeGoogle, FakeMailer, FakeTools
from tests.helpers import Clock, make_settings

EMAIL = "lan@example.com"
PASSWORD = "mat-khau-1"


def no_live():
    raise AssertionError("live session must not be created in auth tests")


def make_api(service: AuthService, settings) -> httpx.AsyncClient:
    app = create_app(settings, FakeTools(), no_live, auth_service=service)
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


@pytest.fixture
def mailer():
    return FakeMailer()


@pytest.fixture
async def api(session_factory, mailer):
    settings = make_settings()
    google = FakeGoogle(GoogleIdentity("g-1", EMAIL, "Lan Google", True))
    # Đồng hồ lấy giờ thật: /me kiểm tra hạn access token theo giờ thật của máy.
    service = AuthService(settings, session_factory, mailer, google, clock=Clock(datetime.now(timezone.utc)))
    async with make_api(service, settings) as client:
        yield client


async def register_and_login(api, mailer) -> dict:
    body = {"email": EMAIL, "password": PASSWORD, "display_name": "Lan"}
    assert (await api.post("/auth/register", json=body)).status_code == 201
    response = await api.post("/auth/verify-email", json={"email": EMAIL, "code": mailer.last_code})
    assert response.status_code == 200
    return response.json()


async def test_register_verify_and_me(api, mailer):
    response = await api.post(
        "/auth/register", json={"email": EMAIL, "password": PASSWORD, "display_name": "Lan"}
    )
    assert response.status_code == 201 and response.json() == {"status": "verification_required"}

    tokens = await register_and_login_after_register(api, mailer)
    assert set(tokens) == {"access_token", "refresh_token", "expires_in", "user"}

    me = await api.get("/me", headers={"Authorization": f"Bearer {tokens['access_token']}"})
    assert me.status_code == 200 and me.json()["email"] == EMAIL


async def register_and_login_after_register(api, mailer) -> dict:
    response = await api.post("/auth/verify-email", json={"email": EMAIL, "code": mailer.last_code})
    assert response.status_code == 200
    return response.json()


async def test_me_requires_a_valid_token(api):
    for headers in ({}, {"Authorization": "Bearer rac"}):
        response = await api.get("/me", headers=headers)
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "invalid_token"


async def test_error_body_shape(api):
    response = await api.post("/auth/login", json={"email": "nobody@example.com", "password": PASSWORD})
    assert response.status_code == 401
    assert response.json() == {
        "error": {"code": "invalid_credentials", "message": "Email hoặc mật khẩu không đúng."}
    }


async def test_validation_errors_become_400(api):
    response = await api.post("/auth/login", json={"email": "khong-phai-email", "password": PASSWORD})
    assert response.status_code == 400 and response.json()["error"]["code"] == "invalid_request"
    response = await api.post("/auth/register", json={"email": EMAIL})
    assert response.status_code == 400 and response.json()["error"]["code"] == "invalid_request"


async def test_rate_limited_has_retry_after(api):
    body = {"email": EMAIL, "password": PASSWORD, "display_name": "Lan"}
    assert (await api.post("/auth/register", json=body)).status_code == 201
    response = await api.post("/auth/register", json=body)
    assert response.status_code == 429
    error = response.json()["error"]
    assert error["code"] == "rate_limited" and 0 < error["retry_after"] <= 60
    assert response.headers["retry-after"] == str(error["retry_after"])


async def test_no_content_endpoints(api):
    unknown = {"email": "nobody@example.com"}
    assert (await api.post("/auth/forgot-password", json=unknown)).status_code == 204
    assert (await api.post("/auth/resend-otp", json={**unknown, "purpose": "verify_email"})).status_code == 204
    assert (await api.post("/auth/logout", json={"refresh_token": "khong-ton-tai"})).status_code == 204


async def test_refresh_and_logout(api, mailer):
    tokens = await register_and_login(api, mailer)
    refreshed = await api.post("/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert refreshed.status_code == 200
    new_refresh = refreshed.json()["refresh_token"]
    assert (await api.post("/auth/logout", json={"refresh_token": new_refresh})).status_code == 204
    again = await api.post("/auth/refresh", json={"refresh_token": new_refresh})
    assert again.status_code == 401 and again.json()["error"]["code"] == "invalid_token"


async def test_login_and_password_reset_endpoints(api, mailer):
    await register_and_login(api, mailer)
    login = await api.post("/auth/login", json={"email": EMAIL, "password": PASSWORD})
    assert login.status_code == 200
    # forgot-password luôn trả 204, dù email có tồn tại hay không
    assert (await api.post("/auth/forgot-password", json={"email": EMAIL})).status_code == 204


async def test_google_endpoint(api):
    response = await api.post("/auth/google", json={"id_token": "x"})
    assert response.status_code == 200 and response.json()["user"]["email"] == EMAIL


async def test_database_down_returns_503(mailer):
    engine = create_async_engine("postgresql+asyncpg://u:p@127.0.0.1:1/none")
    settings = make_settings()
    service = AuthService(settings, make_session_factory(engine), mailer, FakeGoogle(), clock=Clock())
    async with make_api(service, settings) as client:
        response = await client.post("/auth/login", json={"email": EMAIL, "password": PASSWORD})
    await engine.dispose()
    assert response.status_code == 503 and response.json()["error"]["code"] == "service_unavailable"
```

- [ ] **Step 2: Ghi đè `backend/tests/test_main.py`** (WebSocket dùng JWT)

```python
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.auth.tokens import create_access_token
from app.live import OutputTranscript, TurnComplete
from app.main import CLOSE_BUSY, CLOSE_UNAUTHORIZED, create_app
from tests.fakes import FakeLive, FakeTools
from tests.helpers import make_settings


def token(secret=None, ttl_s=900, issued=None) -> str:
    settings = make_settings()
    return create_access_token(
        uuid.uuid4(), "Lan", secret or settings.jwt_secret, ttl_s, issued or datetime.now(timezone.utc)
    )


def auth(**kwargs) -> dict:
    return {"Authorization": f"Bearer {token(**kwargs)}"}


def make_client(live_script=(), max_sessions=3, fail=False):
    sessions: list[FakeLive] = []

    @asynccontextmanager
    async def factory():
        if fail:
            raise RuntimeError("cannot connect")
        live = FakeLive(live_script, hold_open=True)
        sessions.append(live)
        yield live

    app = create_app(make_settings(max_sessions=max_sessions), FakeTools(), factory)
    return TestClient(app), sessions


def test_health():
    client, _ = make_client()
    assert client.get("/health").json() == {"status": "ok"}


@pytest.mark.parametrize(
    "make_headers",
    [
        lambda: {},
        lambda: {"Authorization": "Bearer khong-phai-jwt"},
        lambda: auth(secret="khac" * 12),
        lambda: auth(issued=datetime.now(timezone.utc) - timedelta(hours=1)),
    ],
    ids=["missing", "garbage", "wrong-secret", "expired"],
)
def test_rejects_invalid_token(make_headers):
    # make_headers là hàm để Settings chỉ được tạo khi test chạy (lúc đó mới có biến môi trường).
    client, sessions = make_client()
    with client.websocket_connect("/ws/voice", headers=make_headers()) as ws:
        with pytest.raises(WebSocketDisconnect) as exc:
            ws.receive_text()
    assert exc.value.code == CLOSE_UNAUTHORIZED
    assert sessions == []


def test_full_session_flow():
    client, sessions = make_client([OutputTranscript("Xin chào", True), TurnComplete()])
    with client.websocket_connect("/ws/voice", headers=auth()) as ws:
        assert ws.receive_json() == {"type": "state", "value": "listening"}
        assert ws.receive_json() == {"type": "transcript", "role": "bot", "text": "Xin chào", "final": True}
        assert ws.receive_json() == {"type": "state", "value": "listening"}
        ws.send_bytes(b"\x01\x02")
        ws.send_json({"type": "stop"})
        with pytest.raises(WebSocketDisconnect) as exc:
            ws.receive_text()
    assert exc.value.code == 1000
    assert sessions[0].sent_audio == [b"\x01\x02"]


def test_rejects_when_busy():
    client, _ = make_client(max_sessions=1)
    with client.websocket_connect("/ws/voice", headers=auth()) as first:
        assert first.receive_json()["value"] == "listening"
        with client.websocket_connect("/ws/voice", headers=auth()) as second:
            assert second.receive_json()["code"] == "busy"
            with pytest.raises(WebSocketDisconnect) as exc:
                second.receive_text()
        assert exc.value.code == CLOSE_BUSY
        first.send_json({"type": "stop"})


def test_slot_is_released_after_session():
    client, _ = make_client(max_sessions=1)
    for _ in range(2):
        with client.websocket_connect("/ws/voice", headers=auth()) as ws:
            assert ws.receive_json()["value"] == "listening"
            ws.send_json({"type": "stop"})


def test_reports_gemini_connect_failure():
    client, _ = make_client(fail=True)
    with client.websocket_connect("/ws/voice", headers=auth()) as ws:
        assert ws.receive_json()["code"] == "upstream_closed"
        with pytest.raises(WebSocketDisconnect):
            ws.receive_text()
```

- [ ] **Step 3: Chạy test để thấy fail**

Run: `cd backend && .venv/Scripts/python -m pytest tests/test_auth_routes.py tests/test_main.py -q`
Expected: FAIL (`create_app` chưa nhận `auth_service`, chưa dùng JWT).

- [ ] **Step 4: Viết `backend/app/auth/routes.py`**

```python
from typing import Literal

from fastapi import APIRouter, FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, EmailStr
from sqlalchemy.exc import SQLAlchemyError

from app.auth.errors import AuthError
from app.auth.service import AuthService
from app.auth.tokens import TokenError, authenticate_header
from app.logs import log_event

router = APIRouter()


class RegisterBody(BaseModel):
    email: EmailStr
    password: str
    display_name: str


class VerifyBody(BaseModel):
    email: EmailStr
    code: str


class ResendBody(BaseModel):
    email: EmailStr
    purpose: Literal["verify_email", "reset_password"]


class LoginBody(BaseModel):
    email: EmailStr
    password: str


class RefreshBody(BaseModel):
    refresh_token: str


class ForgotBody(BaseModel):
    email: EmailStr


class ResetBody(BaseModel):
    email: EmailStr
    code: str
    new_password: str


class GoogleBody(BaseModel):
    id_token: str


def _service(request: Request) -> AuthService:
    return request.app.state.auth


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("cf-connecting-ip")  # Cloudflare Tunnel
    if forwarded:
        return forwarded
    return request.client.host if request.client else "unknown"


@router.post("/auth/register", status_code=201)
async def register(body: RegisterBody, request: Request) -> dict:
    await _service(request).register(body.email, body.password, body.display_name, ip=client_ip(request))
    return {"status": "verification_required"}


@router.post("/auth/verify-email")
async def verify_email(body: VerifyBody, request: Request) -> dict:
    return await _service(request).verify_email(body.email, body.code)


@router.post("/auth/resend-otp", status_code=204)
async def resend_otp(body: ResendBody, request: Request) -> Response:
    await _service(request).resend_otp(body.email, body.purpose, ip=client_ip(request))
    return Response(status_code=204)


@router.post("/auth/login")
async def login(body: LoginBody, request: Request) -> dict:
    return await _service(request).login(body.email, body.password, ip=client_ip(request))


@router.post("/auth/refresh")
async def refresh(body: RefreshBody, request: Request) -> dict:
    return await _service(request).refresh(body.refresh_token)


@router.post("/auth/logout", status_code=204)
async def logout(body: RefreshBody, request: Request) -> Response:
    await _service(request).logout(body.refresh_token)
    return Response(status_code=204)


@router.post("/auth/forgot-password", status_code=204)
async def forgot_password(body: ForgotBody, request: Request) -> Response:
    await _service(request).forgot_password(body.email, ip=client_ip(request))
    return Response(status_code=204)


@router.post("/auth/reset-password", status_code=204)
async def reset_password(body: ResetBody, request: Request) -> Response:
    await _service(request).reset_password(body.email, body.code, body.new_password)
    return Response(status_code=204)


@router.post("/auth/google")
async def google(body: GoogleBody, request: Request) -> dict:
    return await _service(request).google_login(body.id_token)


@router.get("/me")
async def me(request: Request) -> dict:
    try:
        claims = authenticate_header(request.headers.get("authorization"), request.app.state.settings.jwt_secret)
    except TokenError as exc:
        raise AuthError("invalid_token") from exc
    return await _service(request).get_user(claims.user_id)


def _error_response(error: AuthError) -> JSONResponse:
    body: dict = {"code": error.code, "message": error.message}
    headers = None
    if error.retry_after is not None:
        body["retry_after"] = error.retry_after
        headers = {"Retry-After": str(error.retry_after)}
    return JSONResponse(status_code=error.status, content={"error": body}, headers=headers)


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AuthError)
    async def auth_error(request: Request, exc: AuthError) -> JSONResponse:
        return _error_response(exc)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        return _error_response(AuthError("invalid_request"))

    async def unavailable(request: Request, exc: Exception) -> JSONResponse:
        log_event("db_unavailable", path=request.url.path, error=type(exc).__name__)
        return _error_response(AuthError("service_unavailable"))

    app.add_exception_handler(SQLAlchemyError, unavailable)
    app.add_exception_handler(OSError, unavailable)
```

- [ ] **Step 5: Ghi đè `backend/app/main.py`**

```python
import json
import time
import uuid
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager, suppress

from fastapi import FastAPI, WebSocket
from qdrant_client import AsyncQdrantClient

from app.auth.google import build_google_verifier
from app.auth.mailer import build_mailer
from app.auth.routes import install_error_handlers
from app.auth.routes import router as auth_router
from app.auth.service import AuthService
from app.auth.tokens import TokenError, authenticate_header
from app.config import Settings
from app.db import make_engine, make_session_factory
from app.embedding import GeminiEmbedder
from app.gemini_client import make_client
from app.live import LiveSession, build_live_config, gemini_live_session
from app.logs import log_event, setup_logging
from app.retriever import KnowledgeRetriever, ToolRunner
from app.voice_bridge import MSG_UPSTREAM_CLOSED, error_event, run_bridge

LiveFactory = Callable[[], AbstractAsyncContextManager[LiveSession]]

CLOSE_NORMAL = 1000
CLOSE_UNAUTHORIZED = 4401
CLOSE_BUSY = 4429
MSG_BUSY = "Máy chủ đang bận, vui lòng thử lại sau ít phút."


class SessionLimiter:
    def __init__(self, max_sessions: int) -> None:
        self._max = max_sessions
        self._active = 0

    def try_acquire(self) -> bool:
        if self._active >= self._max:
            return False
        self._active += 1
        return True

    def release(self) -> None:
        self._active = max(0, self._active - 1)


class WebSocketChannel:
    """AppChannel trên FastAPI WebSocket. Sau khi app ngắt kết nối, mọi lệnh gửi đều bị bỏ qua."""

    def __init__(self, ws: WebSocket) -> None:
        self._ws = ws
        self.closed = False

    async def receive(self) -> bytes | dict | None:
        if self.closed:
            return None
        message = await self._ws.receive()
        if message["type"] == "websocket.disconnect":
            self.closed = True
            return None
        if message.get("bytes") is not None:
            return message["bytes"]
        try:
            data = json.loads(message.get("text") or "")
        except ValueError:
            return {}
        return data if isinstance(data, dict) else {}

    async def send_audio(self, data: bytes) -> None:
        if self.closed:
            return
        try:
            await self._ws.send_bytes(data)
        except Exception:
            self.closed = True

    async def send_event(self, event: dict) -> None:
        if self.closed:
            return
        try:
            await self._ws.send_text(json.dumps(event, ensure_ascii=False))
        except Exception:
            self.closed = True


def create_app(
    settings: Settings,
    tools: ToolRunner,
    live_factory: LiveFactory,
    auth_service: AuthService | None = None,
) -> FastAPI:
    app = FastAPI(title="VietCuE Voicebot")
    app.state.settings = settings
    limiter = SessionLimiter(settings.max_sessions)
    install_error_handlers(app)
    if auth_service is not None:
        app.state.auth = auth_service
        app.include_router(auth_router)

    @app.get("/health")
    async def health() -> dict:
        return {"status": "ok"}

    @app.websocket("/ws/voice")
    async def voice(ws: WebSocket) -> None:
        await ws.accept()
        try:
            claims = authenticate_header(ws.headers.get("authorization"), settings.jwt_secret)
        except TokenError:
            await ws.close(code=CLOSE_UNAUTHORIZED)
            return
        if not limiter.try_acquire():
            await ws.send_text(json.dumps(error_event("busy", MSG_BUSY), ensure_ascii=False))
            await ws.close(code=CLOSE_BUSY)
            return

        session_id = uuid.uuid4().hex[:12]
        channel = WebSocketChannel(ws)
        started = time.perf_counter()
        reason = "internal"
        log_event("session_start", session_id=session_id, user_id=str(claims.user_id))
        try:
            async with live_factory() as live:
                reason = (await run_bridge(channel, live, tools, session_id)).value
        except Exception as exc:
            reason = "upstream_closed"
            log_event("session_error", session_id=session_id, error=f"{type(exc).__name__}: {exc}")
            await channel.send_event(error_event("upstream_closed", MSG_UPSTREAM_CLOSED))
        finally:
            limiter.release()
            log_event(
                "session_end",
                session_id=session_id,
                reason=reason,
                duration_s=round(time.perf_counter() - started, 1),
            )
            if not channel.closed:
                with suppress(Exception):
                    await ws.close(code=CLOSE_NORMAL)

    return app


def build_production_app() -> FastAPI:
    """Entrypoint cho uvicorn: `uvicorn app.main:build_production_app --factory`."""
    setup_logging()
    settings = Settings()
    client = make_client(settings)
    retriever = KnowledgeRetriever(
        AsyncQdrantClient(url=settings.qdrant_url),
        GeminiEmbedder(client, settings.gemini_embed_model, settings.embed_dim),
        settings.collection,
        top_k=settings.top_k,
        score_threshold=settings.score_threshold,
        timeout_s=settings.search_timeout_s,
    )
    config = build_live_config(settings.gemini_voice)
    auth_service = AuthService(
        settings,
        make_session_factory(make_engine(settings.database_url)),
        build_mailer(settings),
        build_google_verifier(settings),
    )
    return create_app(
        settings,
        retriever,
        lambda: gemini_live_session(client, settings.gemini_live_model, config),
        auth_service=auth_service,
    )
```

- [ ] **Step 6: Bỏ `app_token`.** Trong `backend/app/config.py` xoá dòng `app_token: str = ""  # sẽ bỏ ở Task 9`. Trong `backend/tests/test_config.py`: ở `test_settings_reads_env_and_defaults` xoá dòng `monkeypatch.setenv("APP_TOKEN", "t")` và dòng `assert s.app_token == "t"`; ở `test_settings_requires_secrets` xoá dòng `monkeypatch.delenv("APP_TOKEN", raising=False)`. Trong `backend/tests/test_gemini_client.py` đổi `Settings(gemini_api_key="k", app_token="t")` thành `Settings(gemini_api_key="k")` (và thêm file này vào `git add` của Step 8).

- [ ] **Step 7: Chạy test để thấy pass**

Run: `.venv/Scripts/python -m pytest tests/test_auth_routes.py tests/test_main.py tests/test_config.py -v`
Expected: tất cả pass. Sau đó `.venv/Scripts/python -m pytest -q`: toàn bộ pass.

Nếu `test_database_down_returns_503` fail vì lỗi kết nối không bị bắt bởi handler (ví dụ ngoại lệ có kiểu khác `SQLAlchemyError`/`OSError`), **dừng và báo** kiểu ngoại lệ thực tế kèm traceback.

- [ ] **Step 8: Commit**

```bash
cd ..
git add backend/app/auth/routes.py backend/app/main.py backend/app/config.py backend/tests/test_auth_routes.py backend/tests/test_main.py backend/tests/test_config.py
git commit -m "feat(backend): /auth routes, /me, JWT-authenticated /ws/voice; drop APP_TOKEN" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 10: Docker, `mic_client` và kiểm tra thực tế

**Files:**
- Modify: `backend/Dockerfile`, `docker-compose.dev.yml`, `.env.example`, `README.md`, `backend/scripts/mic_client.py`

- [ ] **Step 1: Ghi đè `backend/Dockerfile`**

```dockerfile
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATA_DIR=/srv/data

WORKDIR /srv
COPY pyproject.toml ./
COPY app ./app
RUN pip install --no-cache-dir .
COPY alembic.ini ./
COPY migrations ./migrations
COPY data ./data

EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:build_production_app --factory --host 0.0.0.0 --port 8000"]
```

(Service `indexer` ghi đè `command`, nên không chạy Alembic.)

- [ ] **Step 2: Sửa `docker-compose.dev.yml`.** Thêm `DATABASE_URL` cho cả `indexer` và `backend` (vì `Settings` bắt buộc có nó), và để `backend` chờ Postgres:

Trong `indexer.environment` và `backend.environment` thêm dòng:

```yaml
      DATABASE_URL: postgresql+asyncpg://voicebot:voicebot@postgres:5432/voicebot
```

Trong `backend.depends_on` thêm:

```yaml
      postgres:
        condition: service_healthy
```

(giữ nguyên mục `indexer: condition: service_completed_successfully` đã có). Kiểm tra: `docker compose -f docker-compose.dev.yml config --quiet && echo compose-ok`.

- [ ] **Step 3: Ghi đè `.env.example`**

```dotenv
# Sao chép thành .env và điền giá trị. KHÔNG commit .env.
GEMINI_API_KEY=
GEMINI_LIVE_MODEL=gemini-3.8-live
GEMINI_VOICE=Kore

# Xác thực (JWT_SECRET: chuỗi ngẫu nhiên >= 32 ký tự, ví dụ: python -c "import secrets; print(secrets.token_urlsafe(48))")
JWT_SECRET=
APP_ENV=development
GOOGLE_WEB_CLIENT_ID=

# Email OTP: "console" (in mã ra log, chỉ cho dev) hoặc "resend" (gửi thật, bắt buộc khi APP_ENV=production)
MAILER=console
RESEND_API_KEY=
MAIL_FROM=VietCuE Voicebot <noreply@sonktx.io.vn>

# Chỉ dùng ở production:
TUNNEL_TOKEN=
```

- [ ] **Step 4: Bổ sung `.env` thật** (không in nội dung ra màn hình)

```bash
grep -q '^JWT_SECRET=' .env || printf '\nJWT_SECRET=%s\n' "$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" >> .env
grep -q '^APP_ENV=' .env || printf 'APP_ENV=development\n' >> .env
grep -q '^MAILER=' .env || printf 'MAILER=console\n' >> .env
grep -c -E '^(JWT_SECRET|APP_ENV|MAILER)=' .env
```

Expected: in `3`.

- [ ] **Step 5: Sửa `backend/scripts/mic_client.py`**: thay `--token` bằng đăng nhập email/mật khẩu.

Thêm import ở đầu file: `import urllib.error` và `import urllib.request`. Thêm hàm sau (đặt trước `def main()`):

```python
def login(api_base: str, email: str, password: str) -> str:
    request = urllib.request.Request(
        f"{api_base}/auth/login",
        data=json.dumps({"email": email, "password": password}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return json.load(response)["access_token"]
    except urllib.error.HTTPError as exc:
        raise SystemExit(f"Đăng nhập thất bại ({exc.code}): {exc.read().decode('utf-8', 'replace')}")
```

Thay hàm `main()` bằng:

```python
def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", default="http://localhost:8000")
    parser.add_argument("--url", default="ws://localhost:8000/ws/voice")
    parser.add_argument("--email", required=True)
    parser.add_argument("--password", required=True)
    args = parser.parse_args()
    token = login(args.api, args.email, args.password)
    try:
        asyncio.run(run(args.url, token))
    except KeyboardInterrupt:
        print("\nĐã thoát.")
    except Exception as exc:
        print(f"Kết nối kết thúc: {type(exc).__name__}: {exc}")
```

Cập nhật docstring đầu file cho đúng: lệnh chạy là `mic_client.py --email <email> --password <mật khẩu>`. Kiểm tra: `cd backend && .venv/Scripts/python -m py_compile scripts/mic_client.py && echo compiled-ok`.

- [ ] **Step 6: Cập nhật `README.md`**: thay đoạn "Thử nói chuyện bằng mic laptop" bằng:

````markdown
## Tài khoản và đăng nhập (dev)

Ở local, `MAILER=console`: mã OTP được **in ra log backend** thay vì gửi email.

```bash
curl -X POST localhost:8000/auth/register -H 'Content-Type: application/json' \
  -d '{"email":"ban@example.com","password":"mat-khau-1","display_name":"Bạn"}'
docker compose -f docker-compose.dev.yml logs backend --no-log-prefix | grep otp_console | tail -1   # lấy "code"
curl -X POST localhost:8000/auth/verify-email -H 'Content-Type: application/json' \
  -d '{"email":"ban@example.com","code":"<MÃ 6 SỐ>"}'
```

Thử nói chuyện bằng mic laptop (đeo tai nghe):
`cd backend && .venv/Scripts/python -X utf8 scripts/mic_client.py --email ban@example.com --password mat-khau-1`

Test backend cần Postgres: `docker compose -f docker-compose.dev.yml up -d postgres --wait`, rồi `cd backend && .venv/Scripts/python -m pytest`.
````

- [ ] **Step 7: Build và chạy stack**

```bash
docker compose -f docker-compose.dev.yml up -d --build
docker compose -f docker-compose.dev.yml ps -a --format "table {{.Service}}\t{{.State}}\t{{.Status}}"
curl -s localhost:8000/health
```

Expected: `postgres` và `qdrant` healthy, `backend` healthy, `indexer` thoát với mã 0; `/health` trả `{"status":"ok"}`. Log backend có dòng chạy migration (`Running upgrade -> 0001`). Nếu backend không lên, báo 40 dòng log cuối.

- [ ] **Step 8: Kiểm tra thực tế luồng đăng ký → OTP → đăng nhập → WebSocket**

```bash
API=http://localhost:8000
J='Content-Type: application/json'
curl -s -o /dev/null -w "register=%{http_code}\n" -X POST $API/auth/register -H "$J" \
  -d '{"email":"smoke@example.com","password":"smoke-pass-1","display_name":"Smoke"}'
CODE=$(docker compose -f docker-compose.dev.yml logs backend --no-log-prefix | grep '"event": "otp_console"' | tail -1 | python -c "import sys,json; print(json.loads(sys.stdin.read())['code'])")
curl -s -X POST $API/auth/verify-email -H "$J" -d "{\"email\":\"smoke@example.com\",\"code\":\"$CODE\"}" > /tmp/verify.json
python -c "import json; d=json.load(open('/tmp/verify.json')); print('verify ok, user=', d['user']['email'])"
TOKEN=$(python -c "import json; print(json.load(open('/tmp/verify.json'))['access_token'])")
curl -s $API/me -H "Authorization: Bearer $TOKEN"; echo
curl -s -o /dev/null -w "login-wrong=%{http_code}\n" -X POST $API/auth/login -H "$J" -d '{"email":"smoke@example.com","password":"sai"}'
cd backend && .venv/Scripts/python -X utf8 - "$TOKEN" <<'EOF'
import asyncio, sys
import websockets

async def main(token):
    async with websockets.connect("ws://localhost:8000/ws/voice", additional_headers={"Authorization": f"Bearer {token}"}) as ws:
        print("ws with token:", await ws.recv())
        await ws.send('{"type":"stop"}')
    try:
        async with websockets.connect("ws://localhost:8000/ws/voice", additional_headers={"Authorization": "Bearer sai"}) as ws:
            await ws.recv()
    except websockets.ConnectionClosed as exc:
        print("ws bad token closed with code:", exc.rcvd.code)

asyncio.run(main(sys.argv[1]))
EOF
rm -f /tmp/verify.json
```

Expected:
- `register=201`.
- `verify ok, user= smoke@example.com`.
- `/me` trả JSON có `email`.
- `login-wrong=401`.
- `ws with token: {"state"...}` (có `"value": "listening"`).
- `ws bad token closed with code: 4401`.

Báo cáo **không in token hay OTP** (chỉ in kết quả pass/fail của từng dòng).

- [ ] **Step 9: Chạy toàn bộ test lần cuối**

Run: `cd backend && PYTHONIOENCODING=utf-8 .venv/Scripts/python -m pytest -q`
Expected: tất cả pass.

- [ ] **Step 10: Commit**

```bash
cd ..
git add backend/Dockerfile docker-compose.dev.yml .env.example README.md backend/scripts/mic_client.py
git status --short | grep -E "(^|/)\.env$" && echo "STOP: .env staged" || true
git commit -m "build: Postgres in compose, Alembic on start, mic client login, docs" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

## Kết thúc Plan 3

Backend có tài khoản đầy đủ: đăng ký, OTP, đăng nhập, refresh, quên mật khẩu, Google (phía server), và `/ws/voice` yêu cầu JWT. Chạy hoàn toàn local với `MAILER=console`.

**Việc còn lại của G1 (cần bạn hoặc plan sau):**
1. **Resend thật:** sau khi bạn tạo tài khoản, xác minh domain `sonktx.io.vn` và có API key, đặt `MAILER=resend`, `RESEND_API_KEY=...` trong `.env`, khởi động lại backend, đăng ký bằng một email thật và kiểm tra thư (kể cả mục spam). Code đã có và đã test bằng mock; chỉ chưa thử với dịch vụ thật.
2. **Google:** cần `GOOGLE_WEB_CLIENT_ID`. Việc kiểm tra `/auth/google` với ID token thật chỉ làm được khi có app Android (Plan 4).
3. **Plan 4:** app Android (màn hình đăng nhập, đăng ký, OTP, quên mật khẩu, lưu token, Google, `VoiceConnector` dùng JWT). Plan 4 được viết sau khi backend này chạy ổn.
