import asyncio
import os
from pathlib import Path

import asyncpg
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.auth import passwords

passwords.configure_for_tests()

TEST_DB_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+asyncpg://voicebot:voicebot@localhost:5433/voicebot_test"
)
BACKEND_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def _base_env(monkeypatch):
    """Mọi test dùng cùng JWT_SECRET và DATABASE_URL; không bị ảnh hưởng bởi môi trường máy."""
    monkeypatch.setenv("JWT_SECRET", "test-secret-test-secret-test-secret-123456")
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql+asyncpg://voicebot:voicebot@localhost:5433/voicebot_test"
    )
    for name in ("APP_ENV", "MAILER", "RESEND_API_KEY", "GOOGLE_WEB_CLIENT_ID"):
        monkeypatch.delenv(name, raising=False)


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
