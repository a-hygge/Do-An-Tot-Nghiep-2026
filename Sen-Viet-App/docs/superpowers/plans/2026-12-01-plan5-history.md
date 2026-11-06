# Plan 5: Lịch sử hội thoại (G2), backend + Android

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Mỗi phiên nói chuyện được lưu lại dưới dạng transcript (chỉ chữ) theo từng tài khoản; app có màn **Lịch sử** (danh sách có tải thêm, xem chi tiết, **xoá từng cuộc** có hộp thoại xác nhận).

**Architecture:** Backend thêm hai bảng `conversations` / `messages` (migration 0002). `TurnAssembler` (logic thuần) gom các mảnh transcript của Gemini Live thành từng lượt; `TranscriptRecorder` đẩy lượt đã xong vào hàng đợi async, một worker ghi vào DB qua `HistoryService` — lỗi DB chỉ được log, phiên nói chuyện không bị ảnh hưởng. `voice_bridge` đưa mọi `LiveEvent` cho recorder (tuỳ chọn), `/ws/voice` tạo recorder theo `user_id` trong JWT. REST: `GET /conversations`, `GET /conversations/{id}`, `DELETE /conversations/{id}` (chỉ chủ sở hữu, người khác nhận 404). Android thêm `HistoryApi` → `HistoryRepository` (làm mới token và thử lại một lần khi gặp 401) → hai ViewModel → hai màn hình, điều hướng bằng `NavHost` lồng trong `HomeScreen`.

**Tech Stack:** FastAPI, SQLAlchemy 2.0 async + Alembic, Postgres 16, pytest + pytest-asyncio (Postgres thật); Kotlin 2.0.0, Compose, navigation-compose 2.8.5, OkHttp 4.12.0 + MockWebServer, kotlinx-serialization.

**Spec:** `docs/superpowers/specs/2026-12-01-accounts-memory-design.md` (mục 3, 5.4, 6.1, 8, 9.1, 9.2). Spec đã được sửa ngày 2026-12-01: **xoá từng cuộc trò chuyện nằm trong phạm vi**, thêm mã lỗi `not_found` (404), danh sách chỉ trả cuộc có ≥ 1 tin nhắn, mở màn Lịch sử thì dừng phiên đang nói.

**Không gồm:** ghi nhớ cá nhân hoá (G3), deploy EC2 (G0/G4), xoá nhiều cuộc / xoá tất cả, tìm kiếm trong lịch sử.

**Quy ước:**
- Lệnh chạy trong **Git Bash** từ `E:/Do-an-2026/vn-culture-voicebot` trừ khi ghi khác. Python dùng `backend/.venv`; lệnh test backend: `cd backend && PYTHONIOENCODING=utf-8 .venv/Scripts/python -m pytest ...`. Test Android: `cd android && ./gradlew testDebugUnitTest --tests "*TênLớp"`.
- **Docker Desktop phải đang chạy** và container `postgres` (cổng 5433) phải khoẻ trước khi chạy test backend có DB: `docker compose -f docker-compose.dev.yml up -d postgres --wait`. Nếu Docker không chạy, **dừng và báo lại**, đừng sửa test.
- `$PKG` = `android/app/src/main/java/com/example/vnculturevoicebot`, `$TEST` = `android/app/src/test/java/com/example/vnculturevoicebot`. Package gốc `com.example.vnculturevoicebot`.
- Test JVM Android dùng `runBlocking<Unit> { ... }`. Mỗi commit kết thúc bằng dòng `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`.
- Không in, ghi log hay commit `.env` và `android/local.properties`. **Không bao giờ log nội dung transcript** (chỉ tên lỗi, id).
- Mã thông báo hiển thị cho người dùng là tiếng Việt.

---

## Cấu trúc file sau Plan 5

```
backend/
├── migrations/versions/0002_history.py          # MỚI
├── app/
│   ├── models.py                                # + Conversation, Message
│   ├── auth/errors.py                           # + not_found (404)
│   ├── history.py                               # MỚI: make_title, HistoryService
│   ├── recorder.py                              # MỚI: Turn, TurnAssembler, ConversationStore, TranscriptRecorder
│   ├── history_routes.py                        # MỚI: GET/GET/DELETE /conversations
│   ├── voice_bridge.py                          # + tham số recorder (TranscriptSink)
│   └── main.py                                  # + history=..., recorder trong /ws/voice, build_production_app
├── scripts/make_dev_user.py                     # MỚI: tạo tài khoản dev đã xác minh
└── tests/
    ├── fakes.py                                 # + FakeConversationStore
    ├── helpers.py                               # + add_conversation
    ├── test_db_schema.py, test_errors.py        # mở rộng
    ├── test_history.py, test_recorder.py, test_history_routes.py   # MỚI
    └── test_voice_bridge.py, test_main.py       # mở rộng

android/app/src/main/java/com/example/vnculturevoicebot/
├── auth/AuthApi.kt                              # tách executeApi + parseApiError dùng chung
├── auth/AuthModels.kt                           # + CODE_NOT_FOUND
├── AppContainer.kt                              # + historyApi, historyRepository
├── history/
│   ├── HistoryModels.kt                         # MỚI: DTO
│   ├── HistoryApi.kt                            # MỚI: interface + HttpHistoryApi
│   ├── HistoryRepository.kt                     # MỚI: interface + DefaultHistoryRepository (401 → refresh → thử lại)
│   └── HistoryFormat.kt                         # MỚI: formatStartedAt, toChatMessages, UNTITLED
└── ui/
    ├── VoiceScreen.kt                           # + mục menu "Lịch sử", MessageBubble thành internal
    ├── HomeScreen.kt                            # + NavHost (voice / history / history/{id})
    └── history/
        ├── HistoryListViewModel.kt, HistoryDetailViewModel.kt
        └── HistoryListScreen.kt, HistoryDetailScreen.kt
```

---

## PHẦN A: BACKEND

### Task 1: Model, migration 0002 và mã lỗi `not_found`

**Files:**
- Modify: `backend/app/models.py`, `backend/app/auth/errors.py`
- Create: `backend/migrations/versions/0002_history.py`
- Test: `backend/tests/test_db_schema.py` (thêm), `backend/tests/test_errors.py` (thêm)

- [ ] **Step 0: Đảm bảo Postgres chạy.** `docker compose -f docker-compose.dev.yml up -d postgres --wait`. Nếu lỗi vì Docker không chạy, dừng và báo lại.

- [ ] **Step 1: Viết test thất bại.** Thêm vào **cuối** `backend/tests/test_errors.py`:

```python
def test_not_found_error():
    err = AuthError("not_found")
    assert (err.code, err.status) == ("not_found", 404)
    assert "Không tìm thấy" in err.message
```

Sửa import ở đầu `backend/tests/test_db_schema.py` thành:

```python
from app.models import Conversation, EmailOtp, Message, RefreshToken, User
```

và thêm vào **cuối** file:

```python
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
```

- [ ] **Step 2: Chạy để thấy thất bại.**
Run: `cd backend && PYTHONIOENCODING=utf-8 .venv/Scripts/python -m pytest tests/test_errors.py tests/test_db_schema.py -v`
Expected: FAIL (`ImportError: cannot import name 'Conversation'` và `KeyError: 'not_found'`).

- [ ] **Step 3: Thêm mã lỗi.** Trong `backend/app/auth/errors.py`, thêm vào bảng `_ERRORS` (ngay sau dòng `"email_taken"`):

```python
    "not_found": (404, "Không tìm thấy cuộc trò chuyện."),
```

- [ ] **Step 4: Thêm model.** Trong `backend/app/models.py`: sửa dòng import `sqlalchemy` đầu file thành

```python
from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, func, text
```

rồi thêm vào **cuối** file:

```python
class Conversation(Base):
    __tablename__ = "conversations"
    # Chỉ mục (user_id, started_at): btree quét ngược được nên đủ cho "mới nhất trước".
    __table_args__ = (Index("ix_conversations_user_started", "user_id", "started_at"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    end_reason: Mapped[str | None] = mapped_column(String(20))
    title: Mapped[str | None] = mapped_column(String(60))


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        CheckConstraint("role in ('user','bot')", name="ck_messages_role"),
        Index("ix_messages_conversation_id_id", "conversation_id", "id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(10), nullable=False)
    # Không dùng hàm text() của SQLAlchemy bên trong lớp này: tên `text` ở đây là cột.
    text: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
```

- [ ] **Step 5: Viết migration** `backend/migrations/versions/0002_history.py`:

```python
"""history: conversations, messages

Revision ID: 0002
Revises: 0001
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def _created_at(name: str) -> sa.Column:
    return sa.Column(name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def upgrade() -> None:
    op.create_table(
        "conversations",
        sa.Column(
            "id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")
        ),
        sa.Column(
            "user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        _created_at("started_at"),
        sa.Column("ended_at", sa.DateTime(timezone=True)),
        sa.Column("end_reason", sa.String(20)),
        sa.Column("title", sa.String(60)),
    )
    op.create_index("ix_conversations_user_started", "conversations", ["user_id", "started_at"])
    op.create_table(
        "messages",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "conversation_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("conversations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("role", sa.String(10), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        _created_at("created_at"),
        sa.CheckConstraint("role in ('user','bot')", name="ck_messages_role"),
    )
    op.create_index("ix_messages_conversation_id_id", "messages", ["conversation_id", "id"])


def downgrade() -> None:
    op.drop_table("messages")
    op.drop_table("conversations")
```

- [ ] **Step 6: Chạy test.**
Run: `cd backend && PYTHONIOENCODING=utf-8 .venv/Scripts/python -m pytest tests/test_errors.py tests/test_db_schema.py -v`
Expected: PASS (fixture `pg_url` tự hạ về `base` rồi nâng lên `head`, nên migration 0002 được chạy thật; không có lỗi `alembic`).

- [ ] **Step 7: Commit.**

```bash
git add backend/app/models.py backend/app/auth/errors.py backend/migrations/versions/0002_history.py backend/tests/test_db_schema.py backend/tests/test_errors.py
git commit -m "feat(backend): conversations and messages tables, not_found error

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 2: `HistoryService` (ghi, liệt kê, chi tiết, xoá)

**Files:**
- Create: `backend/app/history.py`
- Modify: `backend/tests/helpers.py` (thêm `add_conversation`)
- Test: `backend/tests/test_history.py`

- [ ] **Step 1: Thêm helper test.** Trong `backend/tests/helpers.py`: sửa dòng import đầu file thành

```python
import uuid
from datetime import datetime, timedelta, timezone
```

(giữ nguyên các import khác), sửa `from app.models import User` thành `from app.models import Conversation, Message, User`, rồi thêm vào **cuối** file:

```python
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
```

- [ ] **Step 2: Viết test thất bại** `backend/tests/test_history.py`:

```python
import uuid
from datetime import datetime, timedelta

from sqlalchemy import func, select

from app.history import HistoryService, make_title
from app.models import Conversation, Message
from tests.helpers import START, add_conversation, create_user


def test_make_title_collapses_whitespace_and_truncates():
    assert make_title("  Thủ đô   của\nViệt Nam là gì?  ") == "Thủ đô của Việt Nam là gì?"
    assert make_title("   ") is None
    assert make_title("x" * 60) == "x" * 60
    long_title = make_title("a" * 100)
    assert len(long_title) == 60 and long_title.endswith("…")


async def test_open_append_close_roundtrip(session_factory):
    user = await create_user(session_factory)
    service = HistoryService(session_factory)

    conversation_id = await service.open_conversation(user.id)
    await service.append_message(conversation_id, "bot", "Xin chào, tôi có thể giúp gì?")
    await service.append_message(conversation_id, "user", "  Thủ đô của Việt Nam là gì?")
    await service.append_message(conversation_id, "user", "Câu hỏi thứ hai")
    await service.close_conversation(conversation_id, "app_stop")

    detail = await service.get_conversation(user.id, conversation_id)
    # Tiêu đề là câu hỏi đầu tiên của người dùng, không phải lời chào của bot, và không bị câu sau ghi đè.
    assert detail["title"] == "Thủ đô của Việt Nam là gì?"
    assert [(m["role"], m["text"]) for m in detail["messages"]] == [
        ("bot", "Xin chào, tôi có thể giúp gì?"),
        ("user", "  Thủ đô của Việt Nam là gì?"),
        ("user", "Câu hỏi thứ hai"),
    ]
    async with session_factory() as session:
        conversation = (await session.execute(select(Conversation))).scalar_one()
    assert conversation.ended_at is not None and conversation.end_reason == "app_stop"


async def test_list_is_mine_newest_first_and_skips_empty_conversations(session_factory):
    me = await create_user(session_factory, "me@example.com")
    other = await create_user(session_factory, "other@example.com")
    service = HistoryService(session_factory)
    old = await add_conversation(session_factory, me.id, START, title="Cũ")
    new = await add_conversation(session_factory, me.id, START + timedelta(hours=1), title="Mới")
    await add_conversation(session_factory, other.id, START + timedelta(hours=2), title="Của người khác")
    await add_conversation(session_factory, me.id, START + timedelta(hours=3), messages=(), title=None)

    items = await service.list_conversations(me.id, limit=20, before=None)

    assert [item["id"] for item in items] == [str(new), str(old)]
    assert items[0] == {
        "id": str(new),
        "title": "Mới",
        "started_at": (START + timedelta(hours=1)).isoformat(),
        "ended_at": None,
    }


async def test_list_pagination_with_limit_and_before(session_factory):
    me = await create_user(session_factory)
    service = HistoryService(session_factory)
    ids = [await add_conversation(session_factory, me.id, START + timedelta(minutes=i)) for i in range(5)]

    first = await service.list_conversations(me.id, limit=2, before=None)
    assert [item["id"] for item in first] == [str(ids[4]), str(ids[3])]

    cursor = datetime.fromisoformat(first[-1]["started_at"])
    second = await service.list_conversations(me.id, limit=2, before=cursor)
    assert [item["id"] for item in second] == [str(ids[2]), str(ids[1])]

    third = await service.list_conversations(me.id, limit=2, before=datetime.fromisoformat(second[-1]["started_at"]))
    assert [item["id"] for item in third] == [str(ids[0])]


async def test_get_returns_none_for_other_users_or_unknown_conversation(session_factory):
    me = await create_user(session_factory, "me@example.com")
    other = await create_user(session_factory, "other@example.com")
    service = HistoryService(session_factory)
    theirs = await add_conversation(session_factory, other.id, START)

    assert await service.get_conversation(me.id, theirs) is None
    assert await service.get_conversation(me.id, uuid.uuid4()) is None
    assert (await service.get_conversation(other.id, theirs))["id"] == str(theirs)


async def test_delete_removes_conversation_and_its_messages(session_factory):
    me = await create_user(session_factory)
    service = HistoryService(session_factory)
    mine = await add_conversation(session_factory, me.id, START)
    keep = await add_conversation(session_factory, me.id, START + timedelta(hours=1))

    assert await service.delete_conversation(me.id, mine) is True

    assert await service.get_conversation(me.id, mine) is None
    assert await service.get_conversation(me.id, keep) is not None
    async with session_factory() as session:
        remaining = (await session.execute(select(func.count()).select_from(Message))).scalar_one()
    assert remaining == 2  # chỉ còn 2 tin nhắn của cuộc `keep`


async def test_delete_refuses_other_users_conversation(session_factory):
    me = await create_user(session_factory, "me@example.com")
    other = await create_user(session_factory, "other@example.com")
    service = HistoryService(session_factory)
    theirs = await add_conversation(session_factory, other.id, START)

    assert await service.delete_conversation(me.id, theirs) is False
    assert await service.delete_conversation(me.id, uuid.uuid4()) is False
    assert await service.get_conversation(other.id, theirs) is not None
```

- [ ] **Step 3: Chạy để thấy thất bại.**
Run: `cd backend && PYTHONIOENCODING=utf-8 .venv/Scripts/python -m pytest tests/test_history.py -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'app.history'`).

- [ ] **Step 4: Viết `backend/app/history.py`:**

```python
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
```

- [ ] **Step 5: Chạy test.**
Run: `cd backend && PYTHONIOENCODING=utf-8 .venv/Scripts/python -m pytest tests/test_history.py -v`
Expected: 7 passed.

- [ ] **Step 6: Commit.**

```bash
git add backend/app/history.py backend/tests/helpers.py backend/tests/test_history.py
git commit -m "feat(backend): HistoryService (write, list, detail, delete)

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 3: `TurnAssembler` và `TranscriptRecorder`

**Files:**
- Create: `backend/app/recorder.py`
- Modify: `backend/tests/fakes.py` (thêm `FakeConversationStore`)
- Test: `backend/tests/test_recorder.py`

- [ ] **Step 1: Thêm fake store.** Thêm vào **cuối** `backend/tests/fakes.py`:

```python
import uuid  # noqa: E402


class FakeConversationStore:
    """ConversationStore trong bộ nhớ, có thể giả lập DB hỏng / treo."""

    def __init__(
        self,
        *,
        fail_open: bool = False,
        hang_open: bool = False,
        fail_append_times: int = 0,
        fail_close: bool = False,
    ) -> None:
        self.conversation_id = uuid.uuid4()
        self.fail_open = fail_open
        self.hang_open = hang_open
        self.fail_append_times = fail_append_times
        self.fail_close = fail_close
        self.opened_for: list[uuid.UUID] = []
        self.messages: list[tuple[str, str]] = []
        self.closed: list[tuple[uuid.UUID, str]] = []

    async def open_conversation(self, user_id):
        if self.hang_open:
            await asyncio.Event().wait()
        if self.fail_open:
            raise OSError("db down")
        self.opened_for.append(user_id)
        return self.conversation_id

    async def append_message(self, conversation_id, role, text):
        if self.fail_append_times > 0:
            self.fail_append_times -= 1
            raise OSError("db down")
        self.messages.append((role, text))

    async def close_conversation(self, conversation_id, reason):
        if self.fail_close:
            raise OSError("db down")
        self.closed.append((conversation_id, reason))
```

- [ ] **Step 2: Viết test thất bại** `backend/tests/test_recorder.py`:

```python
import uuid

from app import recorder as recorder_module
from app.live import AudioOut, InputTranscript, Interrupted, OutputTranscript, ToolCall, TurnComplete
from app.recorder import Turn, TurnAssembler, TranscriptRecorder
from tests.fakes import FakeConversationStore

USER = uuid.uuid4()


def assemble(events) -> list[Turn]:
    assembler = TurnAssembler()
    turns: list[Turn] = []
    for event in events:
        turns += assembler.feed(event)
    return turns


def test_fragments_are_joined_until_role_switch_or_turn_complete():
    turns = assemble([
        InputTranscript("Thủ đô ", False),
        InputTranscript("là gì", False),
        OutputTranscript(" Hà", False),
        OutputTranscript(" Nội.", False),
        TurnComplete(),
    ])
    assert turns == [Turn("user", "Thủ đô là gì"), Turn("bot", "Hà Nội.")]


def test_finished_flag_closes_the_turn_immediately():
    turns = assemble([InputTranscript("Xin chào", True), InputTranscript("Câu hai", True)])
    assert turns == [Turn("user", "Xin chào"), Turn("user", "Câu hai")]


def test_interrupted_flushes_the_partial_bot_turn():
    turns = assemble([OutputTranscript("Hà Nội là", False), Interrupted(), InputTranscript("Dừng", True)])
    assert turns == [Turn("bot", "Hà Nội là"), Turn("user", "Dừng")]


def test_blank_turns_are_dropped():
    assert assemble([InputTranscript("  ", True), TurnComplete()]) == []


def test_other_events_are_ignored():
    assembler = TurnAssembler()
    assert assembler.feed(AudioOut(b"x")) == []
    assert assembler.feed(ToolCall("c", "tool")) == []
    assert assembler.flush() == []


def test_flush_returns_the_pending_turn_once():
    assembler = TurnAssembler()
    assembler.feed(OutputTranscript("dở dang", False))
    assert assembler.flush() == [Turn("bot", "dở dang")]
    assert assembler.flush() == []


async def test_records_turns_and_closes_the_conversation():
    store = FakeConversationStore()
    recorder = TranscriptRecorder(store, USER, "s1")
    await recorder.start()
    for event in [InputTranscript("Thủ đô là gì", True), OutputTranscript("Hà Nội", False), TurnComplete()]:
        recorder.record(event)

    await recorder.close("app_stop")

    assert store.opened_for == [USER]
    assert store.messages == [("user", "Thủ đô là gì"), ("bot", "Hà Nội")]
    assert store.closed == [(store.conversation_id, "app_stop")]


async def test_close_saves_the_pending_partial_turn():
    store = FakeConversationStore()
    recorder = TranscriptRecorder(store, USER, "s1")
    await recorder.start()
    recorder.record(OutputTranscript("Đang nói dở", False))

    await recorder.close("app_disconnect")

    assert store.messages == [("bot", "Đang nói dở")]


async def test_open_failure_disables_recording_without_raising():
    store = FakeConversationStore(fail_open=True)
    recorder = TranscriptRecorder(store, USER, "s1")
    await recorder.start()
    recorder.record(InputTranscript("Xin chào", True))
    await recorder.close("app_stop")
    assert store.messages == [] and store.closed == []


async def test_open_timeout_disables_recording(monkeypatch):
    monkeypatch.setattr(recorder_module, "OPEN_TIMEOUT_S", 0.05)
    store = FakeConversationStore(hang_open=True)
    recorder = TranscriptRecorder(store, USER, "s1")
    await recorder.start()  # phải trả về sau khoảng 0,05 giây thay vì treo
    recorder.record(InputTranscript("Xin chào", True))
    await recorder.close("app_stop")
    assert store.messages == [] and store.closed == []


async def test_failed_write_does_not_stop_later_writes():
    store = FakeConversationStore(fail_append_times=1)
    recorder = TranscriptRecorder(store, USER, "s1")
    await recorder.start()
    recorder.record(InputTranscript("một", True))
    recorder.record(InputTranscript("hai", True))
    await recorder.close("app_stop")
    assert store.messages == [("user", "hai")]
    assert store.closed == [(store.conversation_id, "app_stop")]


async def test_close_failure_is_swallowed():
    store = FakeConversationStore(fail_close=True)
    recorder = TranscriptRecorder(store, USER, "s1")
    await recorder.start()
    recorder.record(InputTranscript("Xin chào", True))
    await recorder.close("app_stop")  # không được ném
    assert store.messages == [("user", "Xin chào")]


async def test_record_and_close_before_start_are_safe():
    store = FakeConversationStore()
    recorder = TranscriptRecorder(store, USER, "s1")
    recorder.record(InputTranscript("Xin chào", True))
    await recorder.close("app_stop")
    assert store.opened_for == [] and store.messages == [] and store.closed == []
```

- [ ] **Step 3: Chạy để thấy thất bại.**
Run: `cd backend && PYTHONIOENCODING=utf-8 .venv/Scripts/python -m pytest tests/test_recorder.py -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'app.recorder'`).

- [ ] **Step 4: Viết `backend/app/recorder.py`:**

```python
import asyncio
import uuid
from dataclasses import dataclass
from typing import Protocol

from app.live import InputTranscript, Interrupted, LiveEvent, OutputTranscript, TurnComplete
from app.logs import log_event

OPEN_TIMEOUT_S = 3.0  # DB không trả lời thì bỏ ghi lịch sử, không làm chậm phiên nói chuyện
CLOSE_TIMEOUT_S = 5.0


@dataclass(frozen=True)
class Turn:
    role: str  # "user" | "bot"
    text: str


class TurnAssembler:
    """Gom các mảnh transcript của Gemini Live thành từng lượt, cùng quy tắc với app Android:
    mảnh cùng vai trò được nối lại; đổi vai trò, cờ `finished`, bị ngắt lời hoặc hết lượt thì chốt lượt."""

    def __init__(self) -> None:
        self._role: str | None = None
        self._parts: list[str] = []

    def feed(self, event: LiveEvent) -> list[Turn]:
        match event:
            case InputTranscript(text=text, finished=finished):
                return self._add("user", text, finished)
            case OutputTranscript(text=text, finished=finished):
                return self._add("bot", text, finished)
            case Interrupted() | TurnComplete():
                return self.flush()
            case _:
                return []

    def flush(self) -> list[Turn]:
        role, text = self._role, "".join(self._parts).strip()
        self._role, self._parts = None, []
        return [Turn(role, text)] if role and text else []

    def _add(self, role: str, text: str, finished: bool) -> list[Turn]:
        turns: list[Turn] = []
        if self._role is not None and self._role != role:
            turns += self.flush()
        self._role = role
        if text:
            self._parts.append(text)
        if finished:
            turns += self.flush()
        return turns


class ConversationStore(Protocol):
    async def open_conversation(self, user_id: uuid.UUID) -> uuid.UUID: ...
    async def append_message(self, conversation_id: uuid.UUID, role: str, text: str) -> None: ...
    async def close_conversation(self, conversation_id: uuid.UUID, reason: str) -> None: ...


class TranscriptRecorder:
    """Ghi transcript của một phiên. `record()` không chặn: lượt xong được đưa vào hàng đợi, một worker
    ghi dần vào store. Mọi lỗi store chỉ được log (không bao giờ log nội dung transcript)."""

    def __init__(self, store: ConversationStore, user_id: uuid.UUID, session_id: str = "") -> None:
        self._store = store
        self._user_id = user_id
        self._session_id = session_id
        self._assembler = TurnAssembler()
        self._conversation_id: uuid.UUID | None = None
        self._queue: asyncio.Queue[Turn | None] = asyncio.Queue()
        self._worker: asyncio.Task | None = None

    async def start(self) -> None:
        try:
            self._conversation_id = await asyncio.wait_for(
                self._store.open_conversation(self._user_id), timeout=OPEN_TIMEOUT_S
            )
        except Exception as exc:  # DB hỏng hoặc quá chậm: tắt ghi lịch sử cho phiên này
            self._log_failure("history_open_failed", exc)
            return
        self._worker = asyncio.create_task(self._write_loop(self._conversation_id), name="transcript-writer")

    def record(self, event: LiveEvent) -> None:
        if self._conversation_id is None:
            return
        for turn in self._assembler.feed(event):
            self._queue.put_nowait(turn)

    async def close(self, reason: str) -> None:
        conversation_id, worker = self._conversation_id, self._worker
        if conversation_id is None or worker is None:
            return
        self._conversation_id = None  # record() sau đó bị bỏ qua
        for turn in self._assembler.flush():
            self._queue.put_nowait(turn)
        self._queue.put_nowait(None)
        try:
            await asyncio.wait_for(worker, timeout=CLOSE_TIMEOUT_S)
        except Exception as exc:  # quá hạn: worker bị huỷ, các lượt còn lại bị bỏ
            self._log_failure("history_flush_failed", exc)
        try:
            await self._store.close_conversation(conversation_id, reason)
        except Exception as exc:
            self._log_failure("history_close_failed", exc)

    async def _write_loop(self, conversation_id: uuid.UUID) -> None:
        while (turn := await self._queue.get()) is not None:
            try:
                await self._store.append_message(conversation_id, turn.role, turn.text)
            except Exception as exc:
                self._log_failure("history_write_failed", exc)

    def _log_failure(self, event: str, exc: Exception) -> None:
        log_event(event, session_id=self._session_id, error=type(exc).__name__)
```

- [ ] **Step 5: Chạy test.**
Run: `cd backend && PYTHONIOENCODING=utf-8 .venv/Scripts/python -m pytest tests/test_recorder.py -v`
Expected: 13 passed.

- [ ] **Step 6: Commit.**

```bash
git add backend/app/recorder.py backend/tests/fakes.py backend/tests/test_recorder.py
git commit -m "feat(backend): transcript recorder with async writer, DB errors only logged

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 4: Route `/conversations`

**Files:**
- Create: `backend/app/history_routes.py`
- Modify: `backend/app/main.py` (chỉ phần đăng ký router, xem Step 4)
- Test: `backend/tests/test_history_routes.py`

- [ ] **Step 1: Viết test thất bại** `backend/tests/test_history_routes.py`:

```python
import uuid
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.auth.tokens import create_access_token
from app.history import HistoryService
from app.main import create_app
from app.models import Message
from tests.fakes import FakeTools
from tests.helpers import START, add_conversation, create_user, make_settings


def no_live():
    raise AssertionError("live session must not be created in history route tests")


def bearer(user) -> dict:
    settings = make_settings()
    token = create_access_token(user.id, user.display_name, settings.jwt_secret, 900, datetime.now(timezone.utc))
    return {"Authorization": f"Bearer {token}"}


def make_api(history: HistoryService) -> httpx.AsyncClient:
    app = create_app(make_settings(), FakeTools(), no_live, history=history)
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


@pytest.fixture
async def api(session_factory):
    async with make_api(HistoryService(session_factory)) as client:
        yield client


async def test_requires_a_valid_token(api):
    for method, path in [
        ("GET", "/conversations"),
        ("GET", f"/conversations/{uuid.uuid4()}"),
        ("DELETE", f"/conversations/{uuid.uuid4()}"),
    ]:
        response = await api.request(method, path)
        assert response.status_code == 401, path
        assert response.json()["error"]["code"] == "invalid_token"


async def test_list_returns_my_conversations_newest_first(api, session_factory):
    me = await create_user(session_factory, "me@example.com")
    other = await create_user(session_factory, "other@example.com")
    old = await add_conversation(session_factory, me.id, START, title="Cũ")
    new = await add_conversation(session_factory, me.id, START + timedelta(hours=1), title="Mới")
    await add_conversation(session_factory, other.id, START + timedelta(hours=2), title="Của người khác")

    response = await api.get("/conversations", headers=bearer(me))

    assert response.status_code == 200
    items = response.json()["conversations"]
    assert [item["id"] for item in items] == [str(new), str(old)]
    assert items[0] == {
        "id": str(new),
        "title": "Mới",
        "started_at": (START + timedelta(hours=1)).isoformat(),
        "ended_at": None,
    }


async def test_list_pagination_uses_the_before_cursor(api, session_factory):
    me = await create_user(session_factory)
    ids = [await add_conversation(session_factory, me.id, START + timedelta(minutes=i)) for i in range(3)]

    first = (await api.get("/conversations", params={"limit": 2}, headers=bearer(me))).json()["conversations"]
    assert [item["id"] for item in first] == [str(ids[2]), str(ids[1])]

    second = (
        await api.get(
            "/conversations", params={"limit": 2, "before": first[-1]["started_at"]}, headers=bearer(me)
        )
    ).json()["conversations"]
    assert [item["id"] for item in second] == [str(ids[0])]


@pytest.mark.parametrize(
    "params",
    [{"limit": 0}, {"limit": 51}, {"limit": "abc"}, {"before": "khong-phai-ngay"}],
    ids=["zero", "too-big", "not-a-number", "bad-before"],
)
async def test_list_rejects_bad_parameters(api, session_factory, params):
    me = await create_user(session_factory)
    response = await api.get("/conversations", params=params, headers=bearer(me))
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_request"


async def test_detail_returns_messages_in_order(api, session_factory):
    me = await create_user(session_factory)
    conversation_id = await add_conversation(
        session_factory,
        me.id,
        START,
        messages=(("user", "Thủ đô là gì?"), ("bot", "Hà Nội.")),
        title="Thủ đô là gì?",
    )

    response = await api.get(f"/conversations/{conversation_id}", headers=bearer(me))

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == str(conversation_id)
    assert body["title"] == "Thủ đô là gì?"
    assert body["started_at"] == START.isoformat()
    assert [(m["role"], m["text"]) for m in body["messages"]] == [("user", "Thủ đô là gì?"), ("bot", "Hà Nội.")]
    assert "created_at" in body["messages"][0]


async def test_detail_of_someone_elses_or_unknown_conversation_is_404(api, session_factory):
    me = await create_user(session_factory, "me@example.com")
    other = await create_user(session_factory, "other@example.com")
    theirs = await add_conversation(session_factory, other.id, START)

    for target in (theirs, uuid.uuid4()):
        response = await api.get(f"/conversations/{target}", headers=bearer(me))
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "not_found"


async def test_detail_with_malformed_id_is_400(api, session_factory):
    me = await create_user(session_factory)
    response = await api.get("/conversations/khong-phai-uuid", headers=bearer(me))
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_request"


async def test_delete_removes_the_conversation_and_its_messages(api, session_factory):
    me = await create_user(session_factory)
    conversation_id = await add_conversation(session_factory, me.id, START)

    response = await api.delete(f"/conversations/{conversation_id}", headers=bearer(me))

    assert response.status_code == 204
    assert (await api.get(f"/conversations/{conversation_id}", headers=bearer(me))).status_code == 404
    async with session_factory() as session:
        assert (await session.execute(select(func.count()).select_from(Message))).scalar_one() == 0


async def test_cannot_delete_someone_elses_conversation(api, session_factory):
    me = await create_user(session_factory, "me@example.com")
    other = await create_user(session_factory, "other@example.com")
    theirs = await add_conversation(session_factory, other.id, START)

    response = await api.delete(f"/conversations/{theirs}", headers=bearer(me))

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
    assert (await api.get(f"/conversations/{theirs}", headers=bearer(other))).status_code == 200


async def test_database_failure_returns_503(session_factory):
    me = await create_user(session_factory)
    broken = async_sessionmaker(
        create_async_engine("postgresql+asyncpg://x:x@127.0.0.1:1/x"), expire_on_commit=False
    )
    async with make_api(HistoryService(broken)) as client:
        response = await client.get("/conversations", headers=bearer(me))
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "service_unavailable"
```

- [ ] **Step 2: Chạy để thấy thất bại.**
Run: `cd backend && PYTHONIOENCODING=utf-8 .venv/Scripts/python -m pytest tests/test_history_routes.py -v`
Expected: FAIL (`TypeError: create_app() got an unexpected keyword argument 'history'`).

- [ ] **Step 3: Viết `backend/app/history_routes.py`:**

```python
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Query, Request, Response

from app.auth.errors import AuthError
from app.auth.tokens import TokenError, authenticate_header
from app.history import HistoryService

router = APIRouter()


def _history(request: Request) -> HistoryService:
    return request.app.state.history


def _user_id(request: Request) -> uuid.UUID:
    try:
        claims = authenticate_header(request.headers.get("authorization"), request.app.state.settings.jwt_secret)
    except TokenError as exc:
        raise AuthError("invalid_token") from exc
    return claims.user_id


def _parse_before(value: str | None) -> datetime | None:
    """`before` là started_at (ISO 8601) của dòng cuối trang trước. Client phải mã hoá URL (dấu + của múi giờ)."""
    if value is None:
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise AuthError("invalid_request") from exc
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=timezone.utc)


@router.get("/conversations")
async def list_conversations(
    request: Request,
    limit: int = Query(20, ge=1, le=50),
    before: str | None = None,
) -> dict:
    user_id = _user_id(request)
    items = await _history(request).list_conversations(user_id, limit=limit, before=_parse_before(before))
    return {"conversations": items}


@router.get("/conversations/{conversation_id}")
async def get_conversation(conversation_id: uuid.UUID, request: Request) -> dict:
    user_id = _user_id(request)
    detail = await _history(request).get_conversation(user_id, conversation_id)
    if detail is None:
        raise AuthError("not_found")
    return detail


@router.delete("/conversations/{conversation_id}", status_code=204)
async def delete_conversation(conversation_id: uuid.UUID, request: Request) -> Response:
    user_id = _user_id(request)
    if not await _history(request).delete_conversation(user_id, conversation_id):
        raise AuthError("not_found")
    return Response(status_code=204)
```

- [ ] **Step 4: Đăng ký router trong `backend/app/main.py`.** (Phần ghi recorder trong WebSocket làm ở Task 5.) Thêm import:

```python
from app.history import HistoryService
from app.history_routes import router as history_router
```

Sửa chữ ký và thân `create_app`:

```python
def create_app(
    settings: Settings,
    tools: ToolRunner,
    live_factory: LiveFactory,
    auth_service: AuthService | None = None,
    history: HistoryService | None = None,
) -> FastAPI:
    app = FastAPI(title="VietCuE Voicebot")
    app.state.settings = settings
    limiter = SessionLimiter(settings.max_sessions)
    install_error_handlers(app)
    if auth_service is not None:
        app.state.auth = auth_service
        app.include_router(auth_router)
    if history is not None:
        app.state.history = history
        app.include_router(history_router)
```

(giữ nguyên phần còn lại của hàm).

- [ ] **Step 5: Chạy test.**
Run: `cd backend && PYTHONIOENCODING=utf-8 .venv/Scripts/python -m pytest tests/test_history_routes.py tests/test_main.py -v`
Expected: tất cả PASS (test_main vẫn pass vì `history` mặc định `None`).

- [ ] **Step 6: Commit.**

```bash
git add backend/app/history_routes.py backend/app/main.py backend/tests/test_history_routes.py
git commit -m "feat(backend): /conversations routes (list, detail, delete)

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 5: Ghi transcript vào mọi phiên `/ws/voice`

**Files:**
- Modify: `backend/app/voice_bridge.py`, `backend/app/main.py`
- Test: `backend/tests/test_voice_bridge.py` (thêm), `backend/tests/test_main.py` (thêm)

- [ ] **Step 1: Viết test thất bại cho bridge.** Thêm vào **cuối** `backend/tests/test_voice_bridge.py`:

```python
class FakeRecorder:
    def __init__(self) -> None:
        self.events: list = []

    def record(self, event) -> None:
        self.events.append(event)


async def test_every_live_event_is_forwarded_to_the_recorder_in_order():
    events = [
        InputTranscript("Thủ đô là gì", True),
        AudioOut(b"a1"),
        OutputTranscript("Hà Nội", False),
        Interrupted(),
        TurnComplete(),
    ]
    recorder = FakeRecorder()

    await run_bridge(FakeApp(), FakeLive(events), FakeTools(), "s1", recorder)

    assert recorder.events == events
```

- [ ] **Step 2: Viết test thất bại cho WebSocket.** Trong `backend/tests/test_main.py` sửa các dòng import cho đủ:

```python
from app.live import InputTranscript, OutputTranscript, TurnComplete
from tests.fakes import FakeConversationStore, FakeLive, FakeTools
```

(thay cho `from app.live import OutputTranscript, TurnComplete` và `from tests.fakes import FakeLive, FakeTools`), rồi thêm vào **cuối** file:

```python
def make_history_client(script, store):
    @asynccontextmanager
    async def factory():
        yield FakeLive(script, hold_open=True)

    app = create_app(make_settings(), FakeTools(), factory, history=store)
    return TestClient(app)


def auth_for(user_id) -> dict:
    token = create_access_token(
        user_id, "Lan", make_settings().jwt_secret, 900, datetime.now(timezone.utc)
    )
    return {"Authorization": f"Bearer {token}"}


SCRIPT = [InputTranscript("Thủ đô là gì", True), OutputTranscript("Hà Nội.", True), TurnComplete()]


def run_one_turn(client, headers) -> None:
    with client.websocket_connect("/ws/voice", headers=headers) as ws:
        assert ws.receive_json() == {"type": "state", "value": "listening"}
        assert ws.receive_json()["role"] == "user"
        assert ws.receive_json()["role"] == "bot"
        assert ws.receive_json() == {"type": "state", "value": "listening"}
        ws.send_json({"type": "stop"})
        with pytest.raises(WebSocketDisconnect):
            ws.receive_text()


def test_session_transcript_is_recorded_for_the_authenticated_user():
    user_id = uuid.uuid4()
    store = FakeConversationStore()

    run_one_turn(make_history_client(SCRIPT, store), auth_for(user_id))

    assert store.opened_for == [user_id]
    assert store.messages == [("user", "Thủ đô là gì"), ("bot", "Hà Nội.")]
    assert store.closed == [(store.conversation_id, "app_stop")]


def test_session_still_works_when_the_history_database_is_down():
    store = FakeConversationStore(fail_open=True)

    run_one_turn(make_history_client(SCRIPT, store), auth_for(uuid.uuid4()))

    assert store.messages == [] and store.closed == []
```

- [ ] **Step 3: Chạy để thấy thất bại.**
Run: `cd backend && PYTHONIOENCODING=utf-8 .venv/Scripts/python -m pytest tests/test_voice_bridge.py tests/test_main.py -v`
Expected: FAIL (`run_bridge() takes 4 positional arguments but 5 were given`; hai test mới của test_main fail vì chưa ghi).

- [ ] **Step 4: Sửa `backend/app/voice_bridge.py`.**

Sửa import `app.live` để có `LiveEvent`:

```python
from app.live import (
    AudioOut,
    GoAway,
    InputTranscript,
    Interrupted,
    LiveEvent,
    LiveSession,
    OutputTranscript,
    ToolCall,
    TurnComplete,
)
```

Thêm Protocol ngay sau `AppChannel`:

```python
class TranscriptSink(Protocol):
    """Nơi nhận mọi LiveEvent của phiên (TranscriptRecorder). record() không được chặn và không được ném lỗi."""

    def record(self, event: LiveEvent) -> None: ...
```

Sửa `run_bridge`:

```python
async def run_bridge(
    app: AppChannel,
    live: LiveSession,
    tools: ToolRunner,
    session_id: str,
    recorder: TranscriptSink | None = None,
) -> EndReason:
    """Chạy uplink và downlink song song; phía nào kết thúc trước thì kết thúc phiên."""
    await app.send_event(_state("listening"))
    uplink = asyncio.create_task(_uplink(app, live), name="uplink")
    downlink = asyncio.create_task(_Downlink(app, live, tools, session_id, recorder).run(), name="downlink")
```

(giữ nguyên phần còn lại của hàm). Sửa `_Downlink.__init__` và đầu vòng lặp `run`:

```python
    def __init__(
        self,
        app: AppChannel,
        live: LiveSession,
        tools: ToolRunner,
        session_id: str,
        recorder: TranscriptSink | None = None,
    ) -> None:
        self._app = app
        self._live = live
        self._tools = tools
        self._session_id = session_id
        self._recorder = recorder
        self._speaking = False
        self._last_user_speech_at: float | None = None

    async def run(self) -> EndReason:
        async for event in self._live.events():
            if self._recorder is not None:
                self._recorder.record(event)
            match event:
```

(các nhánh `case` bên dưới giữ nguyên).

- [ ] **Step 5: Sửa `backend/app/main.py`.** Thêm import:

```python
from app.recorder import TranscriptRecorder
```

Trong `voice()`, thay đoạn từ `session_id = ...` tới hết `finally` bằng:

```python
        session_id = uuid.uuid4().hex[:12]
        channel = WebSocketChannel(ws)
        recorder = TranscriptRecorder(history, claims.user_id, session_id) if history is not None else None
        started = time.perf_counter()
        reason = "internal"
        log_event("session_start", session_id=session_id, user_id=str(claims.user_id))
        try:
            if recorder is not None:
                await recorder.start()  # lỗi DB chỉ tắt việc ghi lịch sử, không ném
            async with live_factory() as live:
                reason = (await run_bridge(channel, live, tools, session_id, recorder)).value
        except Exception as exc:
            reason = "upstream_closed"
            log_event("session_error", session_id=session_id, error=f"{type(exc).__name__}: {exc}")
            await channel.send_event(error_event("upstream_closed", MSG_UPSTREAM_CLOSED))
        finally:
            limiter.release()
            if recorder is not None:
                await recorder.close(reason)
            log_event(
                "session_end",
                session_id=session_id,
                reason=reason,
                duration_s=round(time.perf_counter() - started, 1),
            )
            if not channel.closed:
                with suppress(Exception):
                    await ws.close(code=CLOSE_NORMAL)
```

- [ ] **Step 6: Chạy toàn bộ test backend.**
Run: `cd backend && PYTHONIOENCODING=utf-8 .venv/Scripts/python -m pytest -q`
Expected: tất cả PASS (135 test cũ + test mới của Task 1–5; không có test nào bị bỏ qua hay đỏ).

- [ ] **Step 7: Commit.**

```bash
git add backend/app/voice_bridge.py backend/app/main.py backend/tests/test_voice_bridge.py backend/tests/test_main.py
git commit -m "feat(backend): record every voice session into conversation history

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 6: Nối vào bản chạy thật, công cụ dev, README, rebuild Docker

**Files:**
- Modify: `backend/app/main.py` (`build_production_app`), `README.md`
- Create: `backend/scripts/make_dev_user.py`

- [ ] **Step 1: Sửa `build_production_app`** trong `backend/app/main.py`: dùng chung một session factory cho cả `AuthService` và `HistoryService`. Thay đoạn tạo `auth_service` và lời gọi `create_app` cuối hàm bằng:

```python
    session_factory = make_session_factory(make_engine(settings.database_url))
    auth_service = AuthService(
        settings,
        session_factory,
        build_mailer(settings),
        build_google_verifier(settings),
    )
    return create_app(
        settings,
        retriever,
        lambda: gemini_live_session(client, settings.gemini_live_model, config),
        auth_service=auth_service,
        history=HistoryService(session_factory),
    )
```

- [ ] **Step 2: Tạo `backend/scripts/make_dev_user.py`** (công cụ dev: tạo tài khoản đã xác minh mà không cần email OTP, để thử nhanh và để dựng dữ liệu demo):

```python
"""Tạo (hoặc đặt lại mật khẩu) một tài khoản ĐÃ XÁC MINH trong DB đang chạy, không cần OTP qua email.

Dùng (từ thư mục backend):
  DATABASE_URL=postgresql+asyncpg://voicebot:voicebot@localhost:5433/voicebot \\
  PYTHONPATH=. .venv/Scripts/python scripts/make_dev_user.py EMAIL MẬT_KHẨU [TÊN]
"""
import asyncio
import os
import sys
from datetime import datetime, timezone

from sqlalchemy import select

from app.auth.passwords import hash_password
from app.db import make_engine, make_session_factory
from app.models import User


async def main(email: str, password: str, name: str) -> None:
    factory = make_session_factory(make_engine(os.environ["DATABASE_URL"]))
    email = email.strip().lower()
    async with factory() as session:
        user = (await session.execute(select(User).where(User.email == email))).scalar_one_or_none()
        if user is None:
            user = User(email=email, display_name=name)
            session.add(user)
        user.password_hash = hash_password(password)
        user.email_verified_at = user.email_verified_at or datetime.now(timezone.utc)
        await session.commit()
    print(f"OK: {email}")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    asyncio.run(main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "Dev"))
```

- [ ] **Step 3: Cập nhật `README.md`.** Ngay sau mục "Tài khoản và đăng nhập (dev)", thêm mục `## Lịch sử hội thoại` gồm: (a) mỗi phiên nói chuyện được lưu transcript (chỉ chữ, không âm thanh) theo tài khoản; (b) ba endpoint `GET /conversations?limit=20&before=<started_at ISO>`, `GET /conversations/{id}`, `DELETE /conversations/{id}` (cần `Authorization: Bearer <access token>`; người không phải chủ sở hữu nhận 404); (c) cách tạo nhanh tài khoản dev bằng `make_dev_user.py` (lệnh ở docstring); (d) lỗi DB không làm hỏng phiên nói chuyện, chỉ có log `history_*_failed`.

- [ ] **Step 4: Chạy toàn bộ test lần cuối.**
Run: `cd backend && PYTHONIOENCODING=utf-8 .venv/Scripts/python -m pytest -q`
Expected: tất cả PASS.

- [ ] **Step 5: Rebuild và khởi động lại backend trong Docker** (Alembic chạy `0002` khi container khởi động):

```bash
docker compose -f docker-compose.dev.yml up -d --build backend
docker compose -f docker-compose.dev.yml ps
docker compose -f docker-compose.dev.yml logs backend --tail 30
curl -s http://localhost:8000/health
curl -s -i http://localhost:8000/conversations | head -5
docker compose -f docker-compose.dev.yml exec postgres psql -U voicebot -d voicebot -c "\dt"
```

Expected: backend `healthy`; log có dòng Alembic `Running upgrade 0001 -> 0002`; `/health` trả `{"status":"ok"}`; `GET /conversations` không token trả `HTTP/1.1 401` kèm `invalid_token`; `\dt` liệt kê `conversations` và `messages`.

- [ ] **Step 6: Commit.**

```bash
git add backend/app/main.py backend/scripts/make_dev_user.py README.md
git commit -m "feat(backend): history in production app, dev user script, docs

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

## PHẦN B: ANDROID

### Task 7: Lớp HTTP dùng chung, `HistoryApi`, `HistoryRepository`

**Files:**
- Modify: `$PKG/auth/AuthApi.kt`, `$PKG/auth/AuthModels.kt`
- Create: `$PKG/history/HistoryModels.kt`, `$PKG/history/HistoryApi.kt`, `$PKG/history/HistoryRepository.kt`
- Test: `$TEST/history/HttpHistoryApiTest.kt`, `$TEST/history/DefaultHistoryRepositoryTest.kt`

- [ ] **Step 1: Tách lớp HTTP dùng chung trong `$PKG/auth/AuthApi.kt`** (để `HttpHistoryApi` dùng lại đúng cách ánh xạ lỗi, không chép lại). Thay hai hàm `private suspend fun post(...)` và `private fun apiError(...)` ở cuối lớp `HttpAuthApi` bằng:

```kotlin
    private suspend fun post(path: String, body: JsonObject): String {
        val request = Request.Builder()
            .url(base + path)
            .post(body.toString().toRequestBody(jsonType))
            .build()
        return client.executeApi(request, json)
    }
}

/** Chạy một lời gọi HTTP và trả thân phản hồi. HTTP lỗi → ApiException theo khuôn lỗi của server; mất mạng → CODE_NETWORK. */
internal suspend fun OkHttpClient.executeApi(request: Request, json: Json): String = withContext(Dispatchers.IO) {
    try {
        newCall(request).execute().use { response ->
            val text = response.body?.string().orEmpty()
            if (!response.isSuccessful) throw parseApiError(json, response.code, text, response.header("Retry-After"))
            text
        }
    } catch (e: IOException) {
        throw ApiException(CODE_NETWORK, AuthMessages.NETWORK)
    }
}

internal fun parseApiError(json: Json, status: Int, text: String, retryAfterHeader: String?): ApiException {
    val parsed = runCatching { json.decodeFromString(ErrorEnvelope.serializer(), text).error }.getOrNull()
    if (parsed != null && parsed.code.isNotEmpty()) {
        return ApiException(
            code = parsed.code,
            message = parsed.message.ifBlank { AuthMessages.GENERIC },
            status = status,
            retryAfter = parsed.retryAfter ?: retryAfterHeader?.toIntOrNull(),
        )
    }
    return ApiException("http_$status", AuthMessages.GENERIC, status)
}
```

(Dấu `}` ở dòng đầu đoạn trên đóng lớp `HttpAuthApi`; xoá `}` đóng lớp cũ ở cuối file để không bị dư.) Các hàm `register`, `verifyEmail`... giữ nguyên.

- [ ] **Step 2: Chạy lại test cũ để chắc chắn việc tách không đổi hành vi.**
Run: `cd android && ./gradlew testDebugUnitTest --tests "*HttpAuthApiTest"`
Expected: PASS (toàn bộ test cũ của `HttpAuthApiTest`).

- [ ] **Step 3: Thêm hằng mã lỗi.** Trong `$PKG/auth/AuthModels.kt`, thêm sau dòng `const val CODE_MAIL_SEND_FAILED = ...`:

```kotlin
const val CODE_NOT_FOUND = "not_found"
```

- [ ] **Step 4: Viết `$PKG/history/HistoryModels.kt`:**

```kotlin
package com.example.vnculturevoicebot.history

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class ConversationSummary(
    val id: String,
    val title: String? = null,
    @SerialName("started_at") val startedAt: String,
    @SerialName("ended_at") val endedAt: String? = null,
)

@Serializable
internal data class ConversationList(val conversations: List<ConversationSummary>)

@Serializable
data class HistoryMessage(
    val role: String,
    val text: String,
    @SerialName("created_at") val createdAt: String,
)

@Serializable
data class ConversationDetail(
    val id: String,
    val title: String? = null,
    @SerialName("started_at") val startedAt: String,
    val messages: List<HistoryMessage>,
)
```

- [ ] **Step 5: Viết test thất bại cho API** `$TEST/history/HttpHistoryApiTest.kt`:

```kotlin
package com.example.vnculturevoicebot.history

import com.example.vnculturevoicebot.auth.CODE_NETWORK
import com.example.vnculturevoicebot.auth.apiFailure
import kotlinx.coroutines.runBlocking
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class HttpHistoryApiTest {
    private val server = MockWebServer()

    @After
    fun tearDown() {
        runCatching { server.shutdown() }
    }

    private fun api(): HttpHistoryApi {
        server.start()
        return HttpHistoryApi(server.url("/").toString())
    }

    @Test
    fun listSendsTokenAndQueryAndParsesItems() = runBlocking<Unit> {
        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """{"conversations":[
                    {"id":"c1","title":"Thủ đô là gì?","started_at":"2026-12-01T09:00:00+00:00","ended_at":null},
                    {"id":"c2","title":null,"started_at":"2026-12-01T08:00:00+00:00","ended_at":"2026-12-01T08:05:00+00:00"}
                ]}""",
            ),
        )

        val items = api().list("tok", 20, "2026-12-01T09:00:00+00:00")

        assertEquals(
            listOf(
                ConversationSummary("c1", "Thủ đô là gì?", "2026-12-01T09:00:00+00:00", null),
                ConversationSummary("c2", null, "2026-12-01T08:00:00+00:00", "2026-12-01T08:05:00+00:00"),
            ),
            items,
        )
        val request = server.takeRequest()
        assertEquals("GET", request.method)
        assertEquals("Bearer tok", request.getHeader("Authorization"))
        assertEquals("/conversations", request.requestUrl!!.encodedPath)
        assertEquals("20", request.requestUrl!!.queryParameter("limit"))
        // Dấu + của múi giờ phải được mã hoá URL, nếu không server đọc thành khoảng trắng.
        assertEquals("2026-12-01T09:00:00+00:00", request.requestUrl!!.queryParameter("before"))
    }

    @Test
    fun listWithoutCursorOmitsBefore() = runBlocking<Unit> {
        server.enqueue(MockResponse().setResponseCode(200).setBody("""{"conversations":[]}"""))

        val items = api().list("tok", 20, null)

        assertEquals(emptyList<ConversationSummary>(), items)
        assertNull(server.takeRequest().requestUrl!!.queryParameter("before"))
    }

    @Test
    fun detailParsesMessages() = runBlocking<Unit> {
        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """{"id":"c1","title":null,"started_at":"2026-12-01T09:00:00+00:00","messages":[
                    {"role":"user","text":"Xin chào","created_at":"2026-12-01T09:00:05+00:00"},
                    {"role":"bot","text":"Chào bạn","created_at":"2026-12-01T09:00:09+00:00"}
                ]}""",
            ),
        )

        val detail = api().detail("tok", "c1")

        assertEquals("c1", detail.id)
        assertNull(detail.title)
        assertEquals(listOf("user" to "Xin chào", "bot" to "Chào bạn"), detail.messages.map { it.role to it.text })
        val request = server.takeRequest()
        assertEquals("GET", request.method)
        assertEquals("/conversations/c1", request.path)
        assertEquals("Bearer tok", request.getHeader("Authorization"))
    }

    @Test
    fun deleteSendsDeleteRequest() = runBlocking<Unit> {
        server.enqueue(MockResponse().setResponseCode(204))

        api().delete("tok", "c1")

        val request = server.takeRequest()
        assertEquals("DELETE", request.method)
        assertEquals("/conversations/c1", request.path)
        assertEquals("Bearer tok", request.getHeader("Authorization"))
    }

    @Test
    fun errorEnvelopeBecomesApiException() = runBlocking<Unit> {
        server.enqueue(
            MockResponse().setResponseCode(404)
                .setBody("""{"error":{"code":"not_found","message":"Không tìm thấy cuộc trò chuyện."}}"""),
        )

        val error = apiFailure { api().delete("tok", "c9") }

        assertEquals("not_found", error.code)
        assertEquals(404, error.status)
        assertEquals("Không tìm thấy cuộc trò chuyện.", error.message)
    }

    @Test
    fun unauthorizedKeepsStatus401() = runBlocking<Unit> {
        server.enqueue(
            MockResponse().setResponseCode(401)
                .setBody("""{"error":{"code":"invalid_token","message":"Phiên đăng nhập không hợp lệ."}}"""),
        )

        val error = apiFailure { api().list("tok", 20, null) }

        assertEquals(401, error.status)
    }

    @Test
    fun unreachableServerBecomesNetworkError() = runBlocking<Unit> {
        val api = api()
        server.shutdown()

        val error = apiFailure { api.list("tok", 20, null) }

        assertEquals(CODE_NETWORK, error.code)
    }
}
```

- [ ] **Step 6: Viết `$PKG/history/HistoryApi.kt`:**

```kotlin
package com.example.vnculturevoicebot.history

import com.example.vnculturevoicebot.auth.ApiException
import com.example.vnculturevoicebot.auth.AuthMessages
import com.example.vnculturevoicebot.auth.CODE_BAD_RESPONSE
import com.example.vnculturevoicebot.auth.executeApi
import java.util.concurrent.TimeUnit
import kotlinx.serialization.KSerializer
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.Json
import okhttp3.HttpUrl
import okhttp3.HttpUrl.Companion.toHttpUrl
import okhttp3.OkHttpClient
import okhttp3.Request

interface HistoryApi {
    suspend fun list(accessToken: String, limit: Int, before: String?): List<ConversationSummary>
    suspend fun detail(accessToken: String, id: String): ConversationDetail
    suspend fun delete(accessToken: String, id: String)
}

class HttpHistoryApi(
    baseUrl: String,
    private val client: OkHttpClient = OkHttpClient.Builder().callTimeout(20, TimeUnit.SECONDS).build(),
) : HistoryApi {

    private val base = baseUrl.trimEnd('/')
    private val json = Json { ignoreUnknownKeys = true }

    override suspend fun list(accessToken: String, limit: Int, before: String?): List<ConversationSummary> {
        val url = urlOf("conversations").newBuilder()
            .addQueryParameter("limit", limit.toString())
            .apply { if (before != null) addQueryParameter("before", before) }
            .build()
        val text = client.executeApi(authorized(url, accessToken).get().build(), json)
        return decode(ConversationList.serializer(), text).conversations
    }

    override suspend fun detail(accessToken: String, id: String): ConversationDetail {
        val text = client.executeApi(authorized(urlOf("conversations", id), accessToken).get().build(), json)
        return decode(ConversationDetail.serializer(), text)
    }

    override suspend fun delete(accessToken: String, id: String) {
        client.executeApi(authorized(urlOf("conversations", id), accessToken).delete().build(), json)
    }

    private fun urlOf(vararg segments: String): HttpUrl =
        base.toHttpUrl().newBuilder().apply { segments.forEach { addPathSegment(it) } }.build()

    private fun authorized(url: HttpUrl, accessToken: String): Request.Builder =
        Request.Builder().url(url).header("Authorization", "Bearer $accessToken")

    private fun <T> decode(serializer: KSerializer<T>, text: String): T = try {
        json.decodeFromString(serializer, text)
    } catch (e: SerializationException) {
        throw ApiException(CODE_BAD_RESPONSE, AuthMessages.GENERIC)
    }
}
```

- [ ] **Step 7: Chạy test API.**
Run: `cd android && ./gradlew testDebugUnitTest --tests "*HttpHistoryApiTest"`
Expected: 7 PASS.

- [ ] **Step 8: Viết test thất bại cho repository** `$TEST/history/DefaultHistoryRepositoryTest.kt`:

```kotlin
package com.example.vnculturevoicebot.history

import com.example.vnculturevoicebot.auth.AccessTokenProvider
import com.example.vnculturevoicebot.auth.ApiException
import com.example.vnculturevoicebot.auth.apiFailure
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Test

private fun unauthorized() = ApiException("invalid_token", "Phiên đăng nhập không hợp lệ.", 401)

private val SAMPLE = listOf(ConversationSummary("c1", "Hỏi", "2026-12-01T09:00:00+00:00", null))

private class RecordingTokens : AccessTokenProvider {
    val forceFlags = mutableListOf<Boolean>()

    override suspend fun accessToken(forceRefresh: Boolean): String {
        forceFlags += forceRefresh
        return if (forceRefresh) "fresh" else "stale"
    }
}

private class ScriptedApi : HistoryApi {
    val results = ArrayDeque<Result<List<ConversationSummary>>>()
    val tokensSeen = mutableListOf<String>()
    var lastLimit: Int? = null
    var lastBefore: String? = "unset"

    override suspend fun list(accessToken: String, limit: Int, before: String?): List<ConversationSummary> {
        tokensSeen += accessToken
        lastLimit = limit
        lastBefore = before
        return results.removeFirst().getOrThrow()
    }

    override suspend fun detail(accessToken: String, id: String): ConversationDetail {
        tokensSeen += accessToken
        throw unauthorized()
    }

    override suspend fun delete(accessToken: String, id: String) {
        tokensSeen += accessToken
        throw ApiException("server_error", "Lỗi máy chủ.", 500)
    }
}

class DefaultHistoryRepositoryTest {
    private val api = ScriptedApi()
    private val tokens = RecordingTokens()
    private val repository = DefaultHistoryRepository(api, tokens)

    @Test
    fun listUsesPageSizeAndCursor() = runBlocking<Unit> {
        api.results += Result.success(SAMPLE)

        val items = repository.list("2026-12-01T09:00:00+00:00")

        assertEquals(SAMPLE, items)
        assertEquals(HistoryRepository.PAGE_SIZE, api.lastLimit)
        assertEquals("2026-12-01T09:00:00+00:00", api.lastBefore)
        assertEquals(listOf("stale"), api.tokensSeen)
    }

    @Test
    fun refreshesTokenAndRetriesOnceOn401() = runBlocking<Unit> {
        api.results += Result.failure(unauthorized())
        api.results += Result.success(SAMPLE)

        val items = repository.list(null)

        assertEquals(SAMPLE, items)
        assertEquals(listOf("stale", "fresh"), api.tokensSeen)
        assertEquals(listOf(false, true), tokens.forceFlags)
    }

    @Test
    fun givesUpAfterSecond401() = runBlocking<Unit> {
        api.results += Result.failure(unauthorized())
        api.results += Result.failure(unauthorized())

        val error = apiFailure { repository.list(null) }

        assertEquals(401, error.status)
        assertEquals(listOf("stale", "fresh"), api.tokensSeen)
    }

    @Test
    fun doesNotRetryOtherErrors() = runBlocking<Unit> {
        val error = apiFailure { repository.delete("c1") }

        assertEquals(500, error.status)
        assertEquals(listOf("stale"), api.tokensSeen)
        assertEquals(listOf(false), tokens.forceFlags)
    }
}
```

- [ ] **Step 9: Viết `$PKG/history/HistoryRepository.kt`:**

```kotlin
package com.example.vnculturevoicebot.history

import com.example.vnculturevoicebot.auth.AccessTokenProvider
import com.example.vnculturevoicebot.auth.ApiException

/** Lịch sử hội thoại của người dùng đang đăng nhập. Lỗi được ném dưới dạng ApiException. */
interface HistoryRepository {
    /** Một trang (tối đa PAGE_SIZE cuộc), mới nhất trước; `before` là startedAt của dòng cuối trang trước. */
    suspend fun list(before: String? = null): List<ConversationSummary>
    suspend fun detail(id: String): ConversationDetail
    suspend fun delete(id: String)

    companion object {
        const val PAGE_SIZE = 20
    }
}

class DefaultHistoryRepository(
    private val api: HistoryApi,
    private val tokens: AccessTokenProvider,
) : HistoryRepository {

    override suspend fun list(before: String?): List<ConversationSummary> =
        authed { api.list(it, HistoryRepository.PAGE_SIZE, before) }

    override suspend fun detail(id: String): ConversationDetail = authed { api.detail(it, id) }

    override suspend fun delete(id: String) = authed { api.delete(it, id) }

    /** Gặp 401 thì làm mới access token và thử lại đúng một lần (spec 6.2). Làm mới thất bại do refresh token
     *  hết hạn thì SessionManager tự chuyển trạng thái về LoggedOut và app quay về màn Đăng nhập. */
    private suspend fun <T> authed(call: suspend (String) -> T): T {
        try {
            return call(tokens.accessToken(false))
        } catch (e: ApiException) {
            if (e.status != 401) throw e
        }
        return call(tokens.accessToken(true))
    }
}
```

- [ ] **Step 10: Chạy test repository và toàn bộ test Android.**
Run: `cd android && ./gradlew testDebugUnitTest`
Expected: PASS toàn bộ (81 test cũ + test mới của Task 7).

- [ ] **Step 11: Commit.**

```bash
git add android/app/src
git commit -m "feat(android): history API and repository with refresh-and-retry on 401

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 8: ViewModel và hàm định dạng

**Files:**
- Create: `$PKG/history/HistoryFormat.kt`, `$PKG/ui/history/HistoryListViewModel.kt`, `$PKG/ui/history/HistoryDetailViewModel.kt`
- Test: `$TEST/history/FakeHistoryRepository.kt`, `$TEST/history/HistoryFormatTest.kt`, `$TEST/ui/history/HistoryListViewModelTest.kt`, `$TEST/ui/history/HistoryDetailViewModelTest.kt`

- [ ] **Step 1: Viết fake và test thất bại.** `$TEST/history/FakeHistoryRepository.kt`:

```kotlin
package com.example.vnculturevoicebot.history

import com.example.vnculturevoicebot.auth.ApiException

class FakeHistoryRepository : HistoryRepository {
    val listCalls = mutableListOf<String?>()
    val deleted = mutableListOf<String>()
    val pages = ArrayDeque<List<ConversationSummary>>()
    var detail: ConversationDetail? = null
    var failure: ApiException? = null
    var deleteFailure: ApiException? = null

    override suspend fun list(before: String?): List<ConversationSummary> {
        listCalls += before
        failure?.let { throw it }
        return pages.removeFirstOrNull() ?: emptyList()
    }

    override suspend fun detail(id: String): ConversationDetail {
        failure?.let { throw it }
        return detail ?: error("detail not set")
    }

    override suspend fun delete(id: String) {
        deleteFailure?.let { throw it }
        deleted += id
    }
}

fun summary(i: Int) = ConversationSummary(
    id = "c$i",
    title = "Câu hỏi $i",
    startedAt = "2026-12-01T09:%02d:00+00:00".format(60 - i),
    endedAt = null,
)
```

`$TEST/history/HistoryFormatTest.kt`:

```kotlin
package com.example.vnculturevoicebot.history

import com.example.vnculturevoicebot.protocol.Role
import java.util.TimeZone
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class HistoryFormatTest {
    @Test
    fun formatsUtcTimestampInTheGivenZone() {
        val vietnam = TimeZone.getTimeZone("Asia/Ho_Chi_Minh")
        assertEquals("16:00 01/12/2026", formatStartedAt("2026-12-01T09:00:00.123456+00:00", vietnam))
        assertEquals("09:00 01/12/2026", formatStartedAt("2026-12-01T09:00:00+00:00", TimeZone.getTimeZone("UTC")))
    }

    @Test
    fun unparsableInputIsReturnedAsIs() {
        assertEquals("hôm qua", formatStartedAt("hôm qua"))
    }

    @Test
    fun mapsDetailMessagesToChatMessages() {
        val detail = ConversationDetail(
            id = "c1",
            title = null,
            startedAt = "2026-12-01T09:00:00+00:00",
            messages = listOf(
                HistoryMessage("user", "Xin chào", "2026-12-01T09:00:05+00:00"),
                HistoryMessage("bot", "Chào bạn", "2026-12-01T09:00:09+00:00"),
            ),
        )

        val chat = detail.toChatMessages()

        assertEquals(listOf(Role.USER, Role.BOT), chat.map { it.role })
        assertEquals(listOf("Xin chào", "Chào bạn"), chat.map { it.text })
        assertEquals(listOf(0L, 1L), chat.map { it.id })
        assertTrue(chat.all { it.final })
    }
}
```

`$TEST/ui/history/HistoryListViewModelTest.kt`:

```kotlin
package com.example.vnculturevoicebot.ui.history

import com.example.vnculturevoicebot.auth.ApiException
import com.example.vnculturevoicebot.auth.CODE_NETWORK
import com.example.vnculturevoicebot.history.FakeHistoryRepository
import com.example.vnculturevoicebot.history.HistoryRepository
import com.example.vnculturevoicebot.history.summary
import com.example.vnculturevoicebot.ui.MainDispatcherRule
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

class HistoryListViewModelTest {
    @get:Rule
    val mainRule = MainDispatcherRule()

    private val repository = FakeHistoryRepository()

    private fun viewModel() = HistoryListViewModel(repository)

    @Test
    fun initLoadsTheFirstPage() {
        repository.pages += listOf(summary(1), summary(2))

        val vm = viewModel()

        assertEquals(listOf("c1", "c2"), vm.state.value.items.map { it.id })
        assertFalse(vm.state.value.loading)
        assertTrue(vm.state.value.endReached)
        assertEquals(listOf<String?>(null), repository.listCalls)
    }

    @Test
    fun fullPageEnablesLoadMoreWithCursor() {
        val firstPage = (1..HistoryRepository.PAGE_SIZE).map { summary(it) }
        repository.pages += firstPage
        repository.pages += listOf(summary(21), summary(22))
        val vm = viewModel()
        assertFalse(vm.state.value.endReached)

        vm.loadMore()

        assertEquals(HistoryRepository.PAGE_SIZE + 2, vm.state.value.items.size)
        assertTrue(vm.state.value.endReached)
        assertFalse(vm.state.value.loadingMore)
        assertEquals(listOf<String?>(null, firstPage.last().startedAt), repository.listCalls)
    }

    @Test
    fun loadMoreIsIgnoredOnceTheEndIsReached() {
        repository.pages += listOf(summary(1))
        val vm = viewModel()

        vm.loadMore()

        assertEquals(1, repository.listCalls.size)
    }

    @Test
    fun firstLoadErrorIsShownAndRefreshRecovers() {
        repository.failure = ApiException(CODE_NETWORK, "Mất mạng")
        val vm = viewModel()
        assertEquals("Mất mạng", vm.state.value.error)
        assertTrue(vm.state.value.items.isEmpty())
        assertFalse(vm.state.value.loading)

        repository.failure = null
        repository.pages += listOf(summary(1))
        vm.refresh()

        assertNull(vm.state.value.error)
        assertEquals(listOf("c1"), vm.state.value.items.map { it.id })
    }

    @Test
    fun deleteRemovesTheItem() {
        repository.pages += listOf(summary(1), summary(2))
        val vm = viewModel()

        vm.delete("c1")

        assertEquals(listOf("c1"), repository.deleted)
        assertEquals(listOf("c2"), vm.state.value.items.map { it.id })
        assertNull(vm.state.value.error)
    }

    @Test
    fun failedDeleteKeepsTheItemAndShowsTheError() {
        repository.pages += listOf(summary(1))
        val vm = viewModel()
        repository.deleteFailure = ApiException(CODE_NETWORK, "Mất mạng")

        vm.delete("c1")

        assertEquals(listOf("c1"), vm.state.value.items.map { it.id })
        assertEquals("Mất mạng", vm.state.value.error)
    }

    @Test
    fun deleteOfAnAlreadyDeletedItemJustRemovesItLocally() {
        repository.pages += listOf(summary(1))
        val vm = viewModel()
        repository.deleteFailure = ApiException("not_found", "Không tìm thấy cuộc trò chuyện.", 404)

        vm.delete("c1")

        assertTrue(vm.state.value.items.isEmpty())
        assertNull(vm.state.value.error)
    }
}
```

`$TEST/ui/history/HistoryDetailViewModelTest.kt`:

```kotlin
package com.example.vnculturevoicebot.ui.history

import com.example.vnculturevoicebot.auth.ApiException
import com.example.vnculturevoicebot.auth.CODE_NETWORK
import com.example.vnculturevoicebot.history.ConversationDetail
import com.example.vnculturevoicebot.history.FakeHistoryRepository
import com.example.vnculturevoicebot.history.HistoryMessage
import com.example.vnculturevoicebot.ui.MainDispatcherRule
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

class HistoryDetailViewModelTest {
    @get:Rule
    val mainRule = MainDispatcherRule()

    private val repository = FakeHistoryRepository()
    private val detail = ConversationDetail(
        id = "c1",
        title = "Xin chào",
        startedAt = "2026-12-01T09:00:00+00:00",
        messages = listOf(HistoryMessage("user", "Xin chào", "2026-12-01T09:00:05+00:00")),
    )

    @Test
    fun loadsTheConversation() {
        repository.detail = detail

        val vm = HistoryDetailViewModel("c1", repository)

        assertEquals(HistoryDetailState.Loaded(detail), vm.state.value)
    }

    @Test
    fun failureCanBeRetried() {
        repository.failure = ApiException(CODE_NETWORK, "Mất mạng")
        val vm = HistoryDetailViewModel("c1", repository)
        assertEquals(HistoryDetailState.Failed("Mất mạng"), vm.state.value)

        repository.failure = null
        repository.detail = detail
        vm.load()

        assertTrue(vm.state.value is HistoryDetailState.Loaded)
    }
}
```

- [ ] **Step 2: Chạy để thấy thất bại.**
Run: `cd android && ./gradlew testDebugUnitTest --tests "*HistoryFormatTest" --tests "*HistoryListViewModelTest" --tests "*HistoryDetailViewModelTest"`
Expected: FAIL biên dịch (chưa có `formatStartedAt`, `HistoryListViewModel`, `HistoryDetailViewModel`...).

- [ ] **Step 3: Viết `$PKG/history/HistoryFormat.kt`:**

```kotlin
package com.example.vnculturevoicebot.history

import com.example.vnculturevoicebot.protocol.Role
import com.example.vnculturevoicebot.ui.ChatMessage
import java.text.ParseException
import java.text.SimpleDateFormat
import java.util.Locale
import java.util.TimeZone

const val UNTITLED = "Cuộc trò chuyện"

/** `iso` luôn theo UTC (backend chuẩn hoá). Trả về "HH:mm dd/MM/yyyy" theo múi giờ `zone`; không đọc được thì trả nguyên chuỗi. */
fun formatStartedAt(iso: String, zone: TimeZone = TimeZone.getDefault()): String {
    val parser = SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss", Locale.US).apply {
        timeZone = TimeZone.getTimeZone("UTC")
    }
    val date = try {
        parser.parse(iso.take(19))
    } catch (e: ParseException) {
        null
    } ?: return iso
    return SimpleDateFormat("HH:mm dd/MM/yyyy", Locale.US).apply { timeZone = zone }.format(date)
}

/** Chuyển tin nhắn đã lưu thành `ChatMessage` để dùng lại bong bóng chat của màn nói chuyện. */
fun ConversationDetail.toChatMessages(): List<ChatMessage> = messages.mapIndexed { index, message ->
    ChatMessage(index.toLong(), if (message.role == "user") Role.USER else Role.BOT, message.text, final = true)
}
```

- [ ] **Step 4: Viết `$PKG/ui/history/HistoryListViewModel.kt`:**

```kotlin
package com.example.vnculturevoicebot.ui.history

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.vnculturevoicebot.auth.ApiException
import com.example.vnculturevoicebot.auth.AuthMessages
import com.example.vnculturevoicebot.auth.CODE_NOT_FOUND
import com.example.vnculturevoicebot.history.ConversationSummary
import com.example.vnculturevoicebot.history.HistoryRepository
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class HistoryListState(
    val items: List<ConversationSummary> = emptyList(),
    /** Đang tải trang đầu hoặc tải lại. */
    val loading: Boolean = false,
    val loadingMore: Boolean = false,
    val endReached: Boolean = false,
    val error: String? = null,
)

class HistoryListViewModel(private val repository: HistoryRepository) : ViewModel() {

    private val _state = MutableStateFlow(HistoryListState())
    val state: StateFlow<HistoryListState> = _state.asStateFlow()

    private var loadJob: Job? = null

    init {
        refresh()
    }

    fun refresh() {
        loadJob?.cancel()
        _state.update { it.copy(loading = true, loadingMore = false, error = null) }
        loadJob = viewModelScope.launch {
            try {
                val page = repository.list(null)
                _state.value = HistoryListState(items = page, endReached = page.size < HistoryRepository.PAGE_SIZE)
            } catch (e: ApiException) {
                _state.update { it.copy(loading = false, error = e.message ?: AuthMessages.GENERIC) }
            }
        }
    }

    fun loadMore() {
        val current = _state.value
        if (current.loading || current.loadingMore || current.endReached || current.items.isEmpty()) return
        _state.update { it.copy(loadingMore = true, error = null) }
        loadJob = viewModelScope.launch {
            try {
                val page = repository.list(current.items.last().startedAt)
                _state.update {
                    it.copy(
                        items = it.items + page,
                        loadingMore = false,
                        endReached = page.size < HistoryRepository.PAGE_SIZE,
                    )
                }
            } catch (e: ApiException) {
                _state.update { it.copy(loadingMore = false, error = e.message ?: AuthMessages.GENERIC) }
            }
        }
    }

    /** Xoá một cuộc trò chuyện; chỉ gỡ khỏi danh sách khi server đã xoá (hoặc báo không còn tồn tại). */
    fun delete(id: String) {
        viewModelScope.launch {
            try {
                repository.delete(id)
                removeLocally(id)
            } catch (e: ApiException) {
                if (e.code == CODE_NOT_FOUND) {
                    removeLocally(id)
                } else {
                    _state.update { it.copy(error = e.message ?: AuthMessages.GENERIC) }
                }
            }
        }
    }

    private fun removeLocally(id: String) {
        _state.update { s -> s.copy(items = s.items.filterNot { it.id == id }) }
    }
}
```

- [ ] **Step 5: Viết `$PKG/ui/history/HistoryDetailViewModel.kt`:**

```kotlin
package com.example.vnculturevoicebot.ui.history

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.vnculturevoicebot.auth.ApiException
import com.example.vnculturevoicebot.auth.AuthMessages
import com.example.vnculturevoicebot.history.ConversationDetail
import com.example.vnculturevoicebot.history.HistoryRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

sealed interface HistoryDetailState {
    data object Loading : HistoryDetailState
    data class Loaded(val detail: ConversationDetail) : HistoryDetailState
    data class Failed(val message: String) : HistoryDetailState
}

class HistoryDetailViewModel(
    private val id: String,
    private val repository: HistoryRepository,
) : ViewModel() {

    private val _state = MutableStateFlow<HistoryDetailState>(HistoryDetailState.Loading)
    val state: StateFlow<HistoryDetailState> = _state.asStateFlow()

    init {
        load()
    }

    fun load() {
        _state.value = HistoryDetailState.Loading
        viewModelScope.launch {
            _state.value = try {
                HistoryDetailState.Loaded(repository.detail(id))
            } catch (e: ApiException) {
                HistoryDetailState.Failed(e.message ?: AuthMessages.GENERIC)
            }
        }
    }
}
```

- [ ] **Step 6: Chạy test.**
Run: `cd android && ./gradlew testDebugUnitTest`
Expected: PASS toàn bộ.

- [ ] **Step 7: Commit.**

```bash
git add android/app/src
git commit -m "feat(android): history list and detail view models, timestamp formatting

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 9: Màn hình Lịch sử, điều hướng và mục menu

**Files:**
- Create: `$PKG/ui/history/HistoryListScreen.kt`, `$PKG/ui/history/HistoryDetailScreen.kt`
- Modify: `$PKG/AppContainer.kt`, `$PKG/ui/VoiceScreen.kt`, `$PKG/ui/HomeScreen.kt`

- [ ] **Step 1: Nối vào `AppContainer`.** Thêm import `com.example.vnculturevoicebot.history.DefaultHistoryRepository`, `HistoryApi`, `HistoryRepository`, `HttpHistoryApi`, rồi thêm sau dòng `val authRepository`:

```kotlin
    val historyApi: HistoryApi = HttpHistoryApi(BuildConfig.API_BASE_URL)
    val historyRepository: HistoryRepository = DefaultHistoryRepository(historyApi, session)
```

- [ ] **Step 2: Sửa `$PKG/ui/VoiceScreen.kt`.** Chạy `grep -rn "VoiceContent(" android/app/src` để chắc chắn chỉ có một nơi gọi. Rồi:
  - `VoiceScreen` thêm tham số `onOpenHistory: () -> Unit` (sau `onLogout`) và truyền `onOpenHistory = onOpenHistory` vào `VoiceContent`.
  - `VoiceContent` thêm tham số `onOpenHistory: () -> Unit` (sau `onLogout`).
  - Trong `DropdownMenu`, **giữa** `HorizontalDivider()` và mục "Đăng xuất", thêm:

```kotlin
                        DropdownMenuItem(
                            text = { Text("Lịch sử") },
                            onClick = {
                                menuOpen = false
                                onOpenHistory()
                            },
                        )
```

  - Đổi `private fun MessageBubble` thành `internal fun MessageBubble` (màn chi tiết lịch sử dùng lại).

- [ ] **Step 3: Viết `$PKG/ui/history/HistoryListScreen.kt`:**

```kotlin
package com.example.vnculturevoicebot.ui.history

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.example.vnculturevoicebot.history.ConversationSummary
import com.example.vnculturevoicebot.history.UNTITLED
import com.example.vnculturevoicebot.history.formatStartedAt

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun HistoryListScreen(viewModel: HistoryListViewModel, onBack: () -> Unit, onOpen: (String) -> Unit) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    var pendingDelete by remember { mutableStateOf<ConversationSummary?>(null) }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Lịch sử trò chuyện") },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Quay lại")
                    }
                },
            )
        },
    ) { padding ->
        Box(Modifier.fillMaxSize().padding(padding)) {
            when {
                state.loading && state.items.isEmpty() ->
                    CircularProgressIndicator(Modifier.align(Alignment.Center))

                state.items.isEmpty() -> Column(
                    Modifier.align(Alignment.Center).padding(24.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                ) {
                    if (state.error != null) {
                        Text(state.error!!, color = MaterialTheme.colorScheme.error, textAlign = TextAlign.Center)
                        Button(onClick = viewModel::refresh, modifier = Modifier.padding(top = 12.dp)) {
                            Text("Thử lại")
                        }
                    } else {
                        Text("Chưa có cuộc trò chuyện nào.", textAlign = TextAlign.Center)
                    }
                }

                else -> Column(Modifier.fillMaxSize()) {
                    state.error?.let {
                        Text(
                            it,
                            color = MaterialTheme.colorScheme.error,
                            modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 8.dp),
                        )
                    }
                    LazyColumn(Modifier.fillMaxSize()) {
                        items(state.items, key = { it.id }) { item ->
                            ConversationRow(
                                item = item,
                                onOpen = { onOpen(item.id) },
                                onDelete = { pendingDelete = item },
                            )
                            HorizontalDivider()
                        }
                        if (!state.endReached) {
                            item(key = "footer") {
                                // Chân danh sách xuất hiện khi cuộn tới cuối thì tải trang kế tiếp.
                                LaunchedEffect(state.items.size) { viewModel.loadMore() }
                                Box(Modifier.fillMaxWidth().padding(16.dp), contentAlignment = Alignment.Center) {
                                    if (state.loadingMore) CircularProgressIndicator(Modifier.size(24.dp))
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    pendingDelete?.let { target ->
        AlertDialog(
            onDismissRequest = { pendingDelete = null },
            title = { Text("Xoá cuộc trò chuyện?") },
            text = { Text("“${target.title ?: UNTITLED}” sẽ bị xoá vĩnh viễn, không khôi phục được.") },
            confirmButton = {
                TextButton(
                    onClick = {
                        viewModel.delete(target.id)
                        pendingDelete = null
                    },
                ) { Text("Xoá", color = MaterialTheme.colorScheme.error) }
            },
            dismissButton = { TextButton(onClick = { pendingDelete = null }) { Text("Huỷ") } },
        )
    }
}

@Composable
private fun ConversationRow(item: ConversationSummary, onOpen: () -> Unit, onDelete: () -> Unit) {
    Row(
        Modifier
            .fillMaxWidth()
            .clickable(onClick = onOpen)
            .padding(start = 16.dp, top = 8.dp, bottom = 8.dp, end = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(Modifier.weight(1f)) {
            Text(
                item.title ?: UNTITLED,
                style = MaterialTheme.typography.titleMedium,
                maxLines = 2,
                overflow = TextOverflow.Ellipsis,
            )
            Text(
                formatStartedAt(item.startedAt),
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        IconButton(onClick = onDelete) {
            Icon(Icons.Default.Delete, contentDescription = "Xoá cuộc trò chuyện")
        }
    }
}
```

- [ ] **Step 4: Viết `$PKG/ui/history/HistoryDetailScreen.kt`:**

```kotlin
package com.example.vnculturevoicebot.ui.history

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.example.vnculturevoicebot.history.UNTITLED
import com.example.vnculturevoicebot.history.formatStartedAt
import com.example.vnculturevoicebot.history.toChatMessages
import com.example.vnculturevoicebot.ui.MessageBubble

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun HistoryDetailScreen(viewModel: HistoryDetailViewModel, onBack: () -> Unit) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val title = (state as? HistoryDetailState.Loaded)?.detail?.title ?: UNTITLED

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text(title, maxLines = 1, overflow = TextOverflow.Ellipsis) },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Quay lại")
                    }
                },
            )
        },
    ) { padding ->
        Box(Modifier.fillMaxSize().padding(padding)) {
            when (val current = state) {
                HistoryDetailState.Loading -> CircularProgressIndicator(Modifier.align(Alignment.Center))

                is HistoryDetailState.Failed -> Column(
                    Modifier.align(Alignment.Center).padding(24.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                ) {
                    Text(current.message, color = MaterialTheme.colorScheme.error, textAlign = TextAlign.Center)
                    Button(onClick = viewModel::load, modifier = Modifier.padding(top = 12.dp)) { Text("Thử lại") }
                }

                is HistoryDetailState.Loaded -> {
                    val messages = remember(current.detail) { current.detail.toChatMessages() }
                    Column(Modifier.fillMaxSize().padding(horizontal = 16.dp)) {
                        Text(
                            formatStartedAt(current.detail.startedAt),
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.fillMaxWidth().padding(top = 8.dp),
                        )
                        LazyColumn(
                            Modifier.weight(1f).fillMaxWidth(),
                            verticalArrangement = Arrangement.spacedBy(8.dp),
                            contentPadding = PaddingValues(vertical = 12.dp),
                        ) {
                            items(messages, key = { it.id }) { MessageBubble(it) }
                        }
                    }
                }
            }
        }
    }
}
```

- [ ] **Step 5: Viết lại `$PKG/ui/HomeScreen.kt`** (thêm `NavHost` lồng; `VoiceViewModel` vẫn tạo ở đây nên sống qua mọi màn hình; mở Lịch sử thì dừng phiên đang nói để micro không mở khi người dùng đang xem lịch sử):

```kotlin
package com.example.vnculturevoicebot.ui

import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import com.example.vnculturevoicebot.AppContainer
import com.example.vnculturevoicebot.auth.UserDto
import com.example.vnculturevoicebot.ui.history.HistoryDetailScreen
import com.example.vnculturevoicebot.ui.history.HistoryDetailViewModel
import com.example.vnculturevoicebot.ui.history.HistoryListScreen
import com.example.vnculturevoicebot.ui.history.HistoryListViewModel
import kotlinx.coroutines.launch

private const val ROUTE_VOICE = "voice"
private const val ROUTE_HISTORY = "history"
private const val ROUTE_HISTORY_DETAIL = "history/{id}"

@Composable
fun HomeScreen(container: AppContainer, user: UserDto) {
    val scope = rememberCoroutineScope()
    val activity = LocalContext.current.findActivity()
    val nav = rememberNavController()
    val viewModel: VoiceViewModel = viewModel(
        key = "voice-${user.id}",
        factory = viewModelFactory {
            initializer { VoiceViewModel(container.voiceConnector, container.newAudio(), container.session) }
        },
    )
    // Rời màn hình (đăng xuất, phiên hết hạn) thì dừng phiên và xoá transcript; xoay màn hình thì giữ nguyên.
    DisposableEffect(user.id) {
        onDispose { if (activity?.isChangingConfigurations != true) viewModel.clear() }
    }
    NavHost(navController = nav, startDestination = ROUTE_VOICE) {
        composable(ROUTE_VOICE) {
            VoiceScreen(
                viewModel = viewModel,
                userName = user.displayName,
                userEmail = user.email,
                onLogout = {
                    viewModel.clear()
                    scope.launch { container.authRepository.logout() }
                },
                onOpenHistory = {
                    if (viewModel.state.value.sessionActive) viewModel.stop()
                    nav.navigate(ROUTE_HISTORY)
                },
            )
        }
        composable(ROUTE_HISTORY) {
            val listViewModel: HistoryListViewModel = viewModel(
                factory = viewModelFactory { initializer { HistoryListViewModel(container.historyRepository) } },
            )
            HistoryListScreen(
                viewModel = listViewModel,
                onBack = { nav.popBackStack() },
                onOpen = { id -> nav.navigate("$ROUTE_HISTORY/$id") },
            )
        }
        composable(
            ROUTE_HISTORY_DETAIL,
            arguments = listOf(navArgument("id") { type = NavType.StringType }),
        ) { entry ->
            val id = entry.arguments?.getString("id").orEmpty()
            val detailViewModel: HistoryDetailViewModel = viewModel(
                factory = viewModelFactory {
                    initializer { HistoryDetailViewModel(id, container.historyRepository) }
                },
            )
            HistoryDetailScreen(viewModel = detailViewModel, onBack = { nav.popBackStack() })
        }
    }
}
```

- [ ] **Step 6: Build và chạy toàn bộ test.**
Run: `cd android && ./gradlew assembleDebug testDebugUnitTest`
Expected: BUILD SUCCESSFUL, toàn bộ unit test PASS. Nếu `assembleDebug` báo lỗi thiếu icon `Icons.AutoMirrored.Filled.ArrowBack` hoặc `Icons.Default.Delete`, **dừng và báo lại** (không tự thêm thư viện `material-icons-extended`).

- [ ] **Step 7: Commit.**

```bash
git add android/app/src
git commit -m "feat(android): history list and detail screens, delete with confirmation, menu entry

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 10: Thử trên điện thoại (người dùng làm) và ghi nhận

**Việc của người dùng** (Claude đã cài bản mới lên máy bằng `./gradlew installDebug` và chạy `adb reverse tcp:8000 tcp:8000`; backend Docker đã chạy migration 0002):

- [ ] **Step 1:** Mở app → ⋮ → **Lịch sử**: thấy "Chưa có cuộc trò chuyện nào." (nếu tài khoản chưa nói lần nào).
- [ ] **Step 2:** Quay lại, bấm **Nói**, hỏi "Thủ đô của Việt Nam là gì?", nghe trả lời, bấm **Dừng** → ⋮ → Lịch sử: có đúng **một** dòng, tiêu đề là câu hỏi vừa nói, giờ hiển thị đúng giờ Việt Nam.
- [ ] **Step 3:** Bấm vào dòng đó: thấy bong bóng của bạn và của bot, đúng thứ tự; bấm mũi tên quay lại.
- [ ] **Step 4:** Bấm **Nói**, đợi bot trả lời được một nửa rồi mở ⋮ → Lịch sử: phiên tự dừng (bot im), cuộc vừa rồi xuất hiện trong danh sách (phần bot nói dở vẫn được lưu).
- [ ] **Step 5:** Bấm thùng rác ở một dòng → hộp thoại hỏi xác nhận → **Huỷ** thì dòng còn nguyên → bấm lại → **Xoá** thì dòng biến mất; thoát ra mở lại Lịch sử vẫn không thấy (đã xoá trên máy chủ).
- [ ] **Step 6:** Bấm **Nói** rồi **Dừng** ngay, không nói gì: Lịch sử **không** có thêm dòng trống.
- [ ] **Step 7:** Tắt wifi và dữ liệu di động, mở Lịch sử: báo "Không kết nối được máy chủ…" kèm nút **Thử lại**; bật mạng lại, bấm **Thử lại** thì hiện danh sách.
- [ ] **Step 8:** Đăng xuất, đăng nhập bằng tài khoản khác: không thấy lịch sử của tài khoản trước.

**Việc của Claude sau khi người dùng báo kết quả:**
- [ ] Đọc dữ liệu thật trong DB để kiểm tra transcript không bị cắt vụn: `docker compose -f docker-compose.dev.yml exec postgres psql -U voicebot -d voicebot -c "select c.title, m.role, left(m.text, 60) from messages m join conversations c on c.id = m.conversation_id order by m.id"`. Nếu một câu của người dùng bị tách thành nhiều tin nhắn (do `finished` của Gemini tới sau khi bot đã bắt đầu nói), ghi lại như một vấn đề cần xử lý thêm, không sửa lặng lẽ.
- [ ] Kiểm tra log backend không có `history_open_failed` / `history_write_failed` / `history_close_failed`: `docker compose -f docker-compose.dev.yml logs backend | grep history_`.
- [ ] Cập nhật memory `voicebot-project.md` (G2 xong, việc kế tiếp là G3 ghi nhớ) và đánh dấu Plan 5 hoàn tất.

---

## Tự rà soát với spec

| Yêu cầu trong spec | Task |
|---|---|
| Bảng `conversations`, `messages` (mục 3), chỉ mục, CASCADE | 1 |
| `title` = câu hỏi đầu tiên của người dùng, tối đa 60 ký tự | 2 |
| `TranscriptRecorder`: gom lượt, chốt khi đổi vai / `TurnComplete` / ngắt lời / hết phiên; hàng đợi async; lỗi DB chỉ log (5.4, 8) | 3, 5 |
| `GET /conversations?limit&before`, `GET /conversations/{id}` (404 nếu không phải chủ), `DELETE` (đã thêm vào spec) | 4 |
| Phiên vẫn chạy khi Postgres lỗi (8) | 3 (timeout + try/except), 5 (test) |
| `not_found` trong bảng mã lỗi (8) | 1 |
| Người này không xem/xoá được dữ liệu người kia (9.1) | 2, 4 |
| Màn Lịch sử + xem transcript bằng bong bóng chat có sẵn, menu ⋮ (6.1) | 9 |
| Gọi API gặp 401 thì làm mới và thử lại một lần (6.2) | 7 |
| Unit test ViewModel + MockWebServer cho API (9.2) | 7, 8 |
| Thử thủ công trên máy thật (9.3 mục 4) | 10 |

**Rủi ro đã biết:** (1) Thứ tự mảnh transcript của Gemini Live (mảnh `finished` của câu hỏi có thể tới sau khi bot bắt đầu trả lời) chưa được kiểm chứng trên dữ liệu thật; `TurnAssembler` dùng đúng quy tắc của app Android (đang chạy đúng trên máy) nhưng Task 10 có bước kiểm tra trực tiếp DB. (2) `LaunchedEffect` ở chân danh sách tải thêm chỉ chạy lại khi số mục đổi, nên lỗi tải thêm không gây vòng lặp thử lại; người dùng bấm "Thử lại" ở màn trống hoặc vào lại màn hình.
