import math
import uuid
from dataclasses import dataclass

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.logs import log_event
from app.models import UserMemory
from app.prompts import FORGET_MEMORY_TOOL, SAVE_MEMORY_TOOL

MAX_CONTENT_CHARS = 200
PROMPT_MEMORY_LIMIT = 100


@dataclass(frozen=True)
class MemoryItem:
    id: int
    content: str


@dataclass(frozen=True)
class SaveResult:
    id: int
    created: bool


class EmptyMemoryError(ValueError):
    """Nội dung ghi nhớ rỗng sau khi chuẩn hoá."""


def normalize(content: str) -> str:
    """Cắt khoảng trắng đầu/cuối và gộp khoảng trắng liên tiếp thành một dấu cách, giữ nguyên hoa/thường."""
    return " ".join(content.split())


class MemoryService:
    """Truy cập DB cho bộ nhớ người dùng; mỗi thao tác tự mở một session."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = session_factory

    async def list_latest(self, user_id: uuid.UUID, limit: int = PROMPT_MEMORY_LIMIT) -> list[MemoryItem]:
        stmt = (
            select(UserMemory)
            .where(UserMemory.user_id == user_id)
            .order_by(UserMemory.updated_at.desc(), UserMemory.id.desc())
            .limit(limit)
        )
        async with self._sessions() as session:
            rows = (await session.execute(stmt)).scalars().all()
        return [MemoryItem(id=r.id, content=r.content) for r in rows]

    async def save(self, user_id: uuid.UUID, content: str) -> SaveResult:
        cleaned = normalize(content)
        if not cleaned:
            raise EmptyMemoryError("memory content is empty")
        cleaned = cleaned[:MAX_CONTENT_CHARS]

        async with self._sessions() as session:
            existing_id = (
                await session.execute(
                    select(UserMemory.id)
                    .where(
                        UserMemory.user_id == user_id,
                        func.lower(UserMemory.content) == cleaned.lower(),
                    )
                    .order_by(UserMemory.updated_at.desc(), UserMemory.id.desc())
                    .limit(1)
                )
            ).scalar_one_or_none()
            if existing_id is not None:
                await session.execute(
                    update(UserMemory)
                    .where(UserMemory.id == existing_id)
                    .values(updated_at=func.now())
                )
                await session.commit()
                return SaveResult(id=existing_id, created=False)

            row = UserMemory(user_id=user_id, content=cleaned)
            session.add(row)
            await session.commit()
            return SaveResult(id=row.id, created=True)

    async def forget(self, user_id: uuid.UUID, memory_id: int) -> bool:
        async with self._sessions() as session:
            result = await session.execute(
                delete(UserMemory)
                .where(UserMemory.id == memory_id, UserMemory.user_id == user_id)
                .returning(UserMemory.id)
            )
            deleted = result.scalar_one_or_none() is not None
            await session.commit()
            return deleted


def _parse_memory_id(raw: object) -> int | None:
    if isinstance(raw, bool):
        return None
    if isinstance(raw, int):
        return raw
    if isinstance(raw, float):
        return int(raw) if math.isfinite(raw) and raw.is_integer() else None
    if isinstance(raw, str):
        try:
            return int(raw.strip())
        except ValueError:
            return None
    return None


class SessionMemoryTools:
    """Thực thi save_memory / forget_memory trong phạm vi một phiên nói chuyện. Không ném lỗi ra ngoài."""

    def __init__(self, service: MemoryService, user_id: uuid.UUID, session_id: str) -> None:
        self._service = service
        self._user_id = user_id
        self._session_id = session_id

    async def run(self, name: str, args: dict) -> dict:
        try:
            if name == SAVE_MEMORY_TOOL:
                return await self._save(args)
            if name == FORGET_MEMORY_TOOL:
                return await self._forget(args)
            return {"status": "error"}
        except Exception as exc:
            log_event(
                "memory_tool_failed",
                session_id=self._session_id,
                tool=name,
                error=type(exc).__name__,
            )
            return {"status": "error"}

    async def _save(self, args: dict) -> dict:
        raw = args.get("content")
        if not isinstance(raw, str):
            return {"status": "error", "reason": "empty"}
        try:
            result = await self._service.save(self._user_id, raw)
        except EmptyMemoryError:
            return {"status": "error", "reason": "empty"}
        log_event(
            "memory_saved",
            session_id=self._session_id,
            memory_id=result.id,
            created=result.created,
        )
        return {"status": "saved" if result.created else "duplicate", "id": result.id}

    async def _forget(self, args: dict) -> dict:
        memory_id = _parse_memory_id(args.get("memory_id"))
        if memory_id is None:
            return {"status": "error", "reason": "invalid_id"}
        deleted = await self._service.forget(self._user_id, memory_id)
        if not deleted:
            return {"status": "not_found"}
        log_event(
            "memory_forgotten",
            session_id=self._session_id,
            memory_id=memory_id,
        )
        return {"status": "forgotten"}
