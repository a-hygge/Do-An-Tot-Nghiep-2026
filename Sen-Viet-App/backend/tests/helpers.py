import uuid
from datetime import datetime, timedelta, timezone

from app.auth.passwords import hash_password
from app.config import Settings
from app.models import Conversation, Message, User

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
    birth_year: int | None = None,
    gender: str | None = None,
) -> User:
    async with session_factory() as session:
        user = User(
            email=email,
            display_name=name,
            password_hash=hash_password(password) if password else None,
            email_verified_at=START if verified else None,
            google_sub=google_sub,
            birth_year=birth_year,
            gender=gender,
        )
        session.add(user)
        await session.commit()
        return user


async def add_conversation(
    session_factory,
    user_id: uuid.UUID,
    started_at: datetime,
    messages: tuple[tuple[str, str], ...] = (("user", "Xin chào"), ("bot", "Chào bạn")),
    title: str | None = "Xin chào",
) -> uuid.UUID:
    """Chèn thẳng một cuộc trò chuyện (có started_at cụ thể để kiểm tra thứ tự và phân trang)."""
    async with session_factory() as session:
        conversation = Conversation(user_id=user_id, started_at=started_at, title=title)
        session.add(conversation)
        await session.flush()
        for role, text in messages:
            session.add(Message(conversation_id=conversation.id, role=role, text=text))
        await session.commit()
        return conversation.id
