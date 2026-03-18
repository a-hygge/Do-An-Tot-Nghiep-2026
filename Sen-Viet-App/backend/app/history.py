import uuid
from datetime import datetime, timezone

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models import Conversation, Message

TITLE_MAX = 60


def make_title(text: str) -> str | None:
    """Tiêu đề từ câu hỏi đầu tiên: gộp khoảng trắng, tối đa 60 ký tự (tính cả dấu …)."""
    cleaned = " ".join(text.split())
    if not cleaned:
        return None
    if len(cleaned) <= TITLE_MAX:
        return cleaned
    return cleaned[: TITLE_MAX - 1].rstrip() + "…"


def _iso(value: datetime | None) -> str | None:
    """ISO 8601 theo UTC (app Android dựa vào việc này để hiển thị giờ địa phương)."""
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()


class HistoryService:
    """Mọi truy cập DB của lịch sử hội thoại; mỗi thao tác tự mở một session."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = session_factory

    # --- ghi (dùng bởi TranscriptRecorder) ---

    async def open_conversation(self, user_id: uuid.UUID) -> uuid.UUID:
        async with self._sessions() as session:
            conversation = Conversation(user_id=user_id)
            session.add(conversation)
            await session.commit()
            return conversation.id

    async def append_message(self, conversation_id: uuid.UUID, role: str, text: str) -> None:
        async with self._sessions() as session:
            session.add(Message(conversation_id=conversation_id, role=role, text=text))
            if role == "user":
                title = make_title(text)
                if title:
                    # Chỉ đặt tiêu đề một lần: câu hỏi đầu tiên của người dùng.
                    await session.execute(
                        update(Conversation)
                        .where(Conversation.id == conversation_id, Conversation.title.is_(None))
                        .values(title=title)
                    )
            await session.commit()

    async def close_conversation(self, conversation_id: uuid.UUID, reason: str) -> None:
        async with self._sessions() as session:
            await session.execute(
                update(Conversation)
                .where(Conversation.id == conversation_id)
                .values(ended_at=func.now(), end_reason=reason[:20])
            )
            await session.commit()

    # --- đọc / xoá (dùng bởi REST) ---

    async def list_conversations(
        self, user_id: uuid.UUID, *, limit: int, before: datetime | None
    ) -> list[dict]:
        has_messages = select(Message.id).where(Message.conversation_id == Conversation.id).exists()
        stmt = (
            select(Conversation)
            .where(Conversation.user_id == user_id, has_messages)
            .order_by(Conversation.started_at.desc(), Conversation.id.desc())
            .limit(limit)
        )
        if before is not None:
            stmt = stmt.where(Conversation.started_at < before)
        async with self._sessions() as session:
            rows = (await session.execute(stmt)).scalars().all()
        return [
            {
                "id": str(c.id),
                "title": c.title,
                "started_at": _iso(c.started_at),
                "ended_at": _iso(c.ended_at),
            }
            for c in rows
        ]

    async def get_conversation(self, user_id: uuid.UUID, conversation_id: uuid.UUID) -> dict | None:
        async with self._sessions() as session:
            conversation = (
                await session.execute(
                    select(Conversation).where(
                        Conversation.id == conversation_id, Conversation.user_id == user_id
                    )
                )
            ).scalar_one_or_none()
            if conversation is None:
                return None
            messages = (
                await session.execute(
                    select(Message).where(Message.conversation_id == conversation_id).order_by(Message.id)
                )
            ).scalars().all()
        return {
            "id": str(conversation.id),
            "title": conversation.title,
            "started_at": _iso(conversation.started_at),
            "messages": [
                {"role": m.role, "text": m.text, "created_at": _iso(m.created_at)} for m in messages
            ],
        }

    async def delete_conversation(self, user_id: uuid.UUID, conversation_id: uuid.UUID) -> bool:
        """Xoá cuộc trò chuyện của chính người dùng (tin nhắn xoá theo ON DELETE CASCADE)."""
        async with self._sessions() as session:
            result = await session.execute(
                delete(Conversation)
                .where(Conversation.id == conversation_id, Conversation.user_id == user_id)
                .returning(Conversation.id)
            )
            deleted = result.scalar_one_or_none() is not None
            await session.commit()
            return deleted
