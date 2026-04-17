import json
import logging
import uuid

from sqlalchemy import func, select
import pytest

from app.memory import (
    EmptyMemoryError,
    MAX_CONTENT_CHARS,
    MemoryItem,
    MemoryService,
    SaveResult,
    SessionMemoryTools,
    normalize,
)
from app.models import UserMemory
from app.prompts import FORGET_MEMORY_TOOL, SAVE_MEMORY_TOOL
from tests.helpers import create_user


def test_normalize_trims_and_collapses_whitespace_preserving_case():
    assert normalize("  Tên là   Lan,\n\tquê   ở Huế  ") == "Tên là Lan, quê ở Huế"
    assert normalize("   \t\n ") == ""


async def test_save_creates_new_memory_and_lists_it(session_factory):
    user = await create_user(session_factory, "lan@example.com")
    svc = MemoryService(session_factory)

    res = await svc.save(user.id, "  Tên là   Lan, quê ở Huế  ")

    assert res == SaveResult(id=res.id, created=True)
    assert await svc.list_latest(user.id) == [MemoryItem(id=res.id, content="Tên là Lan, quê ở Huế")]


async def test_save_duplicate_case_and_whitespace_insensitive_bumps_updated_at(session_factory):
    user = await create_user(session_factory, "lan@example.com")
    svc = MemoryService(session_factory)

    first = await svc.save(user.id, "Quê ở Huế")
    second = await svc.save(user.id, "Thích lịch sử triều Nguyễn")
    dup = await svc.save(user.id, "  quê   Ở  huế \n")

    assert dup == SaveResult(id=first.id, created=False)
    items = await svc.list_latest(user.id)
    assert [m.id for m in items] == [first.id, second.id]
    assert items[0].content == "Quê ở Huế"

    async with session_factory() as s:
        count = (await s.execute(select(func.count()).select_from(UserMemory))).scalar_one()
    assert count == 2


@pytest.mark.parametrize("raw", ["", "   ", "\t\n  "])
async def test_save_rejects_empty_or_whitespace(session_factory, raw):
    user = await create_user(session_factory, "lan@example.com")
    svc = MemoryService(session_factory)

    with pytest.raises(EmptyMemoryError):
        await svc.save(user.id, raw)


async def test_save_truncates_long_content_to_200_chars(session_factory):
    user = await create_user(session_factory, "lan@example.com")
    svc = MemoryService(session_factory)

    long_text = "a" * 300
    res = await svc.save(user.id, long_text)

    assert res.created is True
    [item] = await svc.list_latest(user.id)
    assert len(item.content) == MAX_CONTENT_CHARS == 200
    assert item.content == "a" * 200


async def test_list_latest_orders_newest_first_limits_to_100_and_isolates_users(session_factory):
    lan = await create_user(session_factory, "lan@example.com", name="Lan")
    minh = await create_user(session_factory, "minh@example.com", name="Minh")
    svc = MemoryService(session_factory)

    await svc.save(minh.id, "Ghi nhớ của Minh")
    saved_ids: list[int] = []
    for i in range(105):
        res = await svc.save(lan.id, f"Ghi nhớ số {i}")
        saved_ids.append(res.id)

    items = await svc.list_latest(lan.id)

    assert len(items) == 100
    assert [m.id for m in items] == list(reversed(saved_ids[-100:]))
    assert all("Minh" not in m.content for m in items)


async def test_forget_deletes_only_own_memory(session_factory):
    lan = await create_user(session_factory, "lan@example.com", name="Lan")
    minh = await create_user(session_factory, "minh@example.com", name="Minh")
    svc = MemoryService(session_factory)

    lan_mem = await svc.save(lan.id, "Quê ở Huế")
    minh_mem = await svc.save(minh.id, "Quê ở Đà Nẵng")

    assert await svc.forget(lan.id, minh_mem.id) is False
    assert await svc.forget(lan.id, 999999) is False
    assert await svc.forget(lan.id, lan_mem.id) is True
    assert await svc.forget(lan.id, lan_mem.id) is False

    assert await svc.list_latest(lan.id) == []
    assert await svc.list_latest(minh.id) == [MemoryItem(id=minh_mem.id, content="Quê ở Đà Nẵng")]


async def test_session_memory_tools_save_duplicate_forget_and_logs_without_content(session_factory, caplog):
    user = await create_user(session_factory, "lan@example.com")
    svc = MemoryService(session_factory)
    tools = SessionMemoryTools(svc, user.id, "sess-1")
    secret = "Bí mật quê ở Huế 98765"

    with caplog.at_level(logging.INFO, logger="voicebot"):
        saved = await tools.run(SAVE_MEMORY_TOOL, {"content": secret})
        dup = await tools.run(SAVE_MEMORY_TOOL, {"content": f"  {secret.lower()}  "})
        forgotten = await tools.run(FORGET_MEMORY_TOOL, {"memory_id": saved["id"]})
        missing = await tools.run(FORGET_MEMORY_TOOL, {"memory_id": saved["id"]})

    assert saved == {"status": "saved", "id": saved["id"]}
    assert dup == {"status": "duplicate", "id": saved["id"]}
    assert forgotten == {"status": "forgotten"}
    assert missing == {"status": "not_found"}

    records = [json.loads(r.message) for r in caplog.records if r.name == "voicebot"]
    assert [(r["event"], r["session_id"], r["memory_id"]) for r in records] == [
        ("memory_saved", "sess-1", saved["id"]),
        ("memory_saved", "sess-1", saved["id"]),
        ("memory_forgotten", "sess-1", saved["id"]),
    ]
    assert records[0]["created"] is True
    assert records[1]["created"] is False
    assert secret not in caplog.text
    assert secret.lower() not in caplog.text


@pytest.mark.parametrize("bad_args", [{}, {"content": ""}, {"content": "   "}, {"content": 123}, {"content": None}])
async def test_session_memory_tools_rejects_empty_or_non_string_content(session_factory, bad_args):
    user = await create_user(session_factory, "lan@example.com")
    tools = SessionMemoryTools(MemoryService(session_factory), user.id, "sess-1")

    assert await tools.run(SAVE_MEMORY_TOOL, bad_args) == {"status": "error", "reason": "empty"}


@pytest.mark.parametrize("bad_id", [None, "abc", True, 1.5, {}])
async def test_session_memory_tools_rejects_invalid_memory_id(session_factory, bad_id):
    user = await create_user(session_factory, "lan@example.com")
    tools = SessionMemoryTools(MemoryService(session_factory), user.id, "sess-1")

    assert await tools.run(FORGET_MEMORY_TOOL, {"memory_id": bad_id}) == {
        "status": "error",
        "reason": "invalid_id",
    }


async def test_session_memory_tools_accepts_numeric_string_or_whole_float_id(session_factory):
    user = await create_user(session_factory, "lan@example.com")
    svc = MemoryService(session_factory)
    tools = SessionMemoryTools(svc, user.id, "sess-1")

    m1 = await svc.save(user.id, "Ghi nhớ 1")
    m2 = await svc.save(user.id, "Ghi nhớ 2")

    assert await tools.run(FORGET_MEMORY_TOOL, {"memory_id": str(m1.id)}) == {"status": "forgotten"}
    assert await tools.run(FORGET_MEMORY_TOOL, {"memory_id": float(m2.id)}) == {"status": "forgotten"}


async def test_session_memory_tools_catches_db_error_and_logs_without_content(caplog):
    class FailingMemoryService:
        async def save(self, user_id, content):
            raise RuntimeError(f"db broke while saving {content}")

        async def forget(self, user_id, memory_id):
            raise RuntimeError("db broke")

    tools = SessionMemoryTools(FailingMemoryService(), uuid.uuid4(), "sess-err")
    secret = "Nội dung nhạy cảm tuyệt mật"

    with caplog.at_level(logging.INFO, logger="voicebot"):
        res_save = await tools.run(SAVE_MEMORY_TOOL, {"content": secret})
        res_forget = await tools.run(FORGET_MEMORY_TOOL, {"memory_id": 1})

    assert res_save == {"status": "error"}
    assert res_forget == {"status": "error"}

    records = [json.loads(r.message) for r in caplog.records if r.name == "voicebot"]
    assert len(records) == 2
    assert records[0]["event"] == "memory_tool_failed"
    assert records[0]["session_id"] == "sess-err"
    assert records[0]["tool"] == SAVE_MEMORY_TOOL
    assert records[0]["error"] == "RuntimeError"
    assert records[1]["event"] == "memory_tool_failed"
    assert records[1]["tool"] == FORGET_MEMORY_TOOL
    assert records[1]["error"] == "RuntimeError"
    assert secret not in caplog.text
