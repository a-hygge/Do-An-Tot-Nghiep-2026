from pathlib import Path
import uuid
from datetime import datetime, timezone

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import delete, func, select, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import create_async_engine

from app.models import Conversation, EmailOtp, Message, RefreshToken, User, UserMemory

NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)


async def test_user_roundtrip_and_defaults(session_factory):
    async with session_factory() as s:
        s.add(User(email="a@example.com", display_name="A"))
        await s.commit()
    async with session_factory() as s:
        user = (await s.execute(select(User))).scalar_one()
    assert isinstance(user.id, uuid.UUID)
    assert user.password_hash is None and user.email_verified_at is None and user.google_sub is None
    assert user.birth_year is None and user.gender is None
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


async def test_conversation_and_messages_roundtrip(session_factory):
    async with session_factory() as s:
        user = User(email="a@example.com", display_name="A")
        s.add(user)
        await s.flush()
        conversation = Conversation(user_id=user.id, title="Thủ đô là gì?")
        s.add(conversation)
        await s.flush()
        s.add(Message(conversation_id=conversation.id, role="user", text="Thủ đô là gì?"))
        s.add(Message(conversation_id=conversation.id, role="bot", text="Hà Nội."))
        await s.commit()
    async with session_factory() as s:
        conversation = (await s.execute(select(Conversation))).scalar_one()
        messages = (await s.execute(select(Message).order_by(Message.id))).scalars().all()
    assert isinstance(conversation.id, uuid.UUID)
    assert conversation.started_at is not None and conversation.ended_at is None and conversation.end_reason is None
    assert [m.role for m in messages] == ["user", "bot"]
    assert messages[0].id < messages[1].id
    assert messages[0].created_at is not None


async def test_conversations_and_messages_cascade_from_user(session_factory):
    async with session_factory() as s:
        user = User(email="a@example.com", display_name="A")
        s.add(user)
        await s.flush()
        conversation = Conversation(user_id=user.id)
        s.add(conversation)
        await s.flush()
        s.add(Message(conversation_id=conversation.id, role="user", text="hi"))
        await s.commit()
    async with session_factory() as s:
        await s.execute(delete(User))
        await s.commit()
        assert (await s.execute(select(func.count()).select_from(Conversation))).scalar_one() == 0
        assert (await s.execute(select(func.count()).select_from(Message))).scalar_one() == 0


async def test_deleting_a_conversation_removes_its_messages_but_not_the_user(session_factory):
    async with session_factory() as s:
        user = User(email="a@example.com", display_name="A")
        s.add(user)
        await s.flush()
        conversation = Conversation(user_id=user.id)
        s.add(conversation)
        await s.flush()
        s.add(Message(conversation_id=conversation.id, role="user", text="hi"))
        await s.commit()
    async with session_factory() as s:
        await s.execute(delete(Conversation))
        await s.commit()
        assert (await s.execute(select(func.count()).select_from(Message))).scalar_one() == 0
        assert (await s.execute(select(func.count()).select_from(User))).scalar_one() == 1


async def test_message_role_is_constrained(session_factory):
    async with session_factory() as s:
        user = User(email="a@example.com", display_name="A")
        s.add(user)
        await s.flush()
        conversation = Conversation(user_id=user.id)
        s.add(conversation)
        await s.flush()
        s.add(Message(conversation_id=conversation.id, role="system", text="x"))
        with pytest.raises(IntegrityError):
            await s.commit()


async def test_user_memory_roundtrip_and_defaults(session_factory):
    async with session_factory() as s:
        user = User(email="a@example.com", display_name="A")
        s.add(user)
        await s.flush()
        s.add(UserMemory(user_id=user.id, content="Tên là Lan, quê ở Huế"))
        await s.commit()
    async with session_factory() as s:
        memory = (await s.execute(select(UserMemory))).scalar_one()
    assert isinstance(memory.id, int)
    assert memory.content == "Tên là Lan, quê ở Huế"
    assert memory.created_at is not None
    assert memory.updated_at is not None


@pytest.mark.parametrize("bad_content", ["", "   "])
async def test_user_memory_rejects_empty_or_whitespace_content(session_factory, bad_content):
    async with session_factory() as s:
        user = User(email="a@example.com", display_name="A")
        s.add(user)
        await s.flush()
        s.add(UserMemory(user_id=user.id, content=bad_content))
        with pytest.raises(IntegrityError):
            await s.commit()


async def test_user_memory_rejects_content_over_200_chars(session_factory):
    async with session_factory() as s:
        user = User(email="a@example.com", display_name="A")
        s.add(user)
        await s.flush()
        s.add(UserMemory(user_id=user.id, content="a" * 201))
        with pytest.raises(DBAPIError):
            await s.commit()


async def test_user_memories_cascade_when_user_deleted(session_factory):
    async with session_factory() as s:
        user = User(email="a@example.com", display_name="A")
        s.add(user)
        await s.flush()
        s.add(UserMemory(user_id=user.id, content="Thích tìm hiểu lịch sử"))
        await s.commit()
    async with session_factory() as s:
        await s.execute(delete(User))
        await s.commit()
        assert (await s.execute(select(func.count()).select_from(UserMemory))).scalar_one() == 0


def test_migration_0003_downgrade_and_upgrade(pg_url):
    import asyncio

    backend_dir = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "migrations"))
    cfg.set_main_option("sqlalchemy.url", pg_url)

    async def inspect_schema():
        eng = create_async_engine(pg_url)
        try:
            async with eng.connect() as conn:
                has_table = await conn.scalar(
                    text("SELECT to_regclass('public.user_memories') IS NOT NULL")
                )
                index_def = await conn.scalar(
                    text(
                        "SELECT indexdef FROM pg_indexes "
                        "WHERE schemaname = 'public' AND indexname = 'ix_user_memories_user_updated'"
                    )
                )
                return has_table, index_def
        finally:
            await eng.dispose()

    try:
        command.downgrade(cfg, "0002")
        has_table, index_def = asyncio.run(inspect_schema())
        assert has_table is False
        assert index_def is None

        command.upgrade(cfg, "head")
        has_table, index_def = asyncio.run(inspect_schema())
        assert has_table is True
        assert index_def is not None and "updated_at DESC" in index_def
    finally:
        command.upgrade(cfg, "head")


async def test_user_profile_roundtrip_and_gender_constraint(session_factory):
    async with session_factory() as s:
        s.add(User(email="a@example.com", display_name="A", birth_year=1990, gender="male"))
        await s.commit()
    async with session_factory() as s:
        user = (await s.execute(select(User))).scalar_one()
    assert user.birth_year == 1990 and user.gender == "male"

    async with session_factory() as s:
        s.add(User(email="b@example.com", display_name="B", birth_year=1990, gender="other"))
        with pytest.raises(IntegrityError):
            await s.commit()


def test_migration_0004_downgrade_and_upgrade(pg_url):
    import asyncio

    backend_dir = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "migrations"))
    cfg.set_main_option("sqlalchemy.url", pg_url)

    async def inspect_columns():
        eng = create_async_engine(pg_url)
        try:
            async with eng.connect() as conn:
                cols = (
                    await conn.execute(
                        text(
                            "SELECT column_name FROM information_schema.columns "
                            "WHERE table_schema = 'public' AND table_name = 'users' "
                            "AND column_name IN ('birth_year', 'gender')"
                        )
                    )
                ).scalars().all()
                return set(cols)
        finally:
            await eng.dispose()

    try:
        command.downgrade(cfg, "0003")
        assert asyncio.run(inspect_columns()) == set()

        command.upgrade(cfg, "head")
        assert asyncio.run(inspect_columns()) == {"birth_year", "gender"}
    finally:
        command.upgrade(cfg, "head")
