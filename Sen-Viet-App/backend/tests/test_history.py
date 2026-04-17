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
