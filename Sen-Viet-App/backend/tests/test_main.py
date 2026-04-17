import json
import logging
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool
from starlette.websockets import WebSocketDisconnect

from app.auth.service import AuthService
from app.auth.tokens import create_access_token
from app.live import InputTranscript, OutputTranscript, ToolCall, TurnComplete
from app.main import CLOSE_BUSY, CLOSE_UNAUTHORIZED, create_app, session_config
from app.memory import MemoryItem, MemoryService
from app.prompts import FORGET_MEMORY_TOOL, SAVE_MEMORY_TOOL, SYSTEM_PROMPT, SYSTEM_PROMPT_WEB
from tests.fakes import FakeConversationStore, FakeGoogle, FakeLive, FakeMailer, FakeTools
from tests.helpers import create_user, make_settings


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
    async def factory(instruction: str):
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


def make_history_client(script, store):
    @asynccontextmanager
    async def factory(instruction: str):
        yield FakeLive(script, hold_open=True)

    app = create_app(make_settings(), FakeTools(), factory, history=store)
    return TestClient(app)


def auth_for(user_id, name: str = "Lan") -> dict:
    token = create_access_token(
        user_id, name, make_settings().jwt_secret, 900, datetime.now(timezone.utc)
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


def make_memory_client(script, memory):
    instructions: list[str] = []
    sessions: list[FakeLive] = []

    @asynccontextmanager
    async def factory(instruction: str):
        instructions.append(instruction)
        live = FakeLive(script, hold_open=True)
        sessions.append(live)
        yield live

    app = create_app(make_settings(), FakeTools(), factory, memory=memory)
    return TestClient(app), instructions, sessions


@pytest.fixture
async def ws_memory_sessions(pg_url, engine):
    """Session factory với NullPool để dùng an toàn qua event loop riêng của TestClient."""
    eng = create_async_engine(pg_url, poolclass=NullPool)
    yield async_sessionmaker(eng, expire_on_commit=False)
    await eng.dispose()


async def test_voice_session_injects_user_name_and_only_own_memories(ws_memory_sessions, caplog):
    lan = await create_user(ws_memory_sessions, "lan@example.com", name="Lan")
    minh = await create_user(ws_memory_sessions, "minh@example.com", name="Minh")
    memory = MemoryService(ws_memory_sessions)
    lan_mem = await memory.save(lan.id, "Quê ở Huế")
    await memory.save(minh.id, "Quê ở Đà Nẵng")

    client, instructions, _ = make_memory_client([TurnComplete()], memory)
    with caplog.at_level(logging.INFO, logger="voicebot"):
        with client.websocket_connect("/ws/voice", headers=auth_for(lan.id, "Lan")) as ws:
            assert ws.receive_json() == {"type": "state", "value": "listening"}
            assert ws.receive_json() == {"type": "state", "value": "listening"}
            ws.send_json({"type": "stop"})
            with pytest.raises(WebSocketDisconnect):
                ws.receive_text()

    assert len(instructions) == 1
    assert "tên là Lan." in instructions[0]
    assert f"[{lan_mem.id}] Quê ở Huế" in instructions[0]
    assert "Đà Nẵng" not in instructions[0]
    start_logs = [
        json.loads(r.message)
        for r in caplog.records
        if r.name == "voicebot" and json.loads(r.message).get("event") == "session_start"
    ]
    assert len(start_logs) == 1
    assert start_logs[0]["memory_count"] == 1


async def test_voice_session_shows_empty_placeholder_when_user_has_no_memories(ws_memory_sessions):
    lan = await create_user(ws_memory_sessions, "lan@example.com", name="Lan")
    memory = MemoryService(ws_memory_sessions)

    client, instructions, _ = make_memory_client([TurnComplete()], memory)
    with client.websocket_connect("/ws/voice", headers=auth_for(lan.id, "Lan")) as ws:
        assert ws.receive_json() == {"type": "state", "value": "listening"}
        assert ws.receive_json() == {"type": "state", "value": "listening"}
        ws.send_json({"type": "stop"})
        with pytest.raises(WebSocketDisconnect):
            ws.receive_text()

    assert "(chưa có ghi nhớ nào)" in instructions[0]


def test_voice_session_still_runs_when_memory_load_fails(caplog):
    class BrokenMemory:
        async def list_latest(self, user_id):
            raise RuntimeError("db down")

    client, instructions, _ = make_memory_client([TurnComplete()], BrokenMemory())
    with caplog.at_level(logging.INFO, logger="voicebot"):
        with client.websocket_connect("/ws/voice", headers=auth_for(uuid.uuid4(), "Lan")) as ws:
            assert ws.receive_json() == {"type": "state", "value": "listening"}
            assert ws.receive_json() == {"type": "state", "value": "listening"}
            ws.send_json({"type": "stop"})
            with pytest.raises(WebSocketDisconnect):
                ws.receive_text()

    assert "(chưa có ghi nhớ nào)" in instructions[0]
    events = [json.loads(r.message) for r in caplog.records if r.name == "voicebot"]
    assert any(e["event"] == "memory_load_failed" and e["error"] == "RuntimeError" for e in events)
    assert any(e["event"] == "session_start" and e["memory_count"] == 0 for e in events)


async def test_voice_session_save_and_forget_memory_tools_persist_to_db(ws_memory_sessions):
    lan = await create_user(ws_memory_sessions, "lan@example.com", name="Lan")
    minh = await create_user(ws_memory_sessions, "minh@example.com", name="Minh")
    memory = MemoryService(ws_memory_sessions)
    old_mem = await memory.save(lan.id, "Quê ở Huế")
    minh_mem = await memory.save(minh.id, "Quê ở Đà Nẵng")

    script = [
        ToolCall("c1", SAVE_MEMORY_TOOL, {"content": "Hiện sống ở Hà Nội"}),
        ToolCall("c2", FORGET_MEMORY_TOOL, {"memory_id": old_mem.id}),
        ToolCall("c3", FORGET_MEMORY_TOOL, {"memory_id": minh_mem.id}),
        TurnComplete(),
    ]
    client, _, sessions = make_memory_client(script, memory)
    with client.websocket_connect("/ws/voice", headers=auth_for(lan.id, "Lan")) as ws:
        assert ws.receive_json() == {"type": "state", "value": "listening"}
        assert ws.receive_json() == {"type": "state", "value": "listening"}
        ws.send_json({"type": "stop"})
        with pytest.raises(WebSocketDisconnect):
            ws.receive_text()

    lan_items = await memory.list_latest(lan.id)
    assert len(lan_items) == 1
    assert lan_items[0].content == "Hiện sống ở Hà Nội"
    assert await memory.list_latest(minh.id) == [MemoryItem(id=minh_mem.id, content="Quê ở Đà Nẵng")]

    assert sessions[0].tool_responses == [
        ("c1", SAVE_MEMORY_TOOL, {"status": "saved", "id": lan_items[0].id}),
        ("c2", FORGET_MEMORY_TOOL, {"status": "forgotten"}),
        ("c3", FORGET_MEMORY_TOOL, {"status": "not_found"}),
    ]


def make_profile_client(script, auth_service):
    instructions: list[str] = []

    @asynccontextmanager
    async def factory(instruction: str):
        instructions.append(instruction)
        yield FakeLive(script, hold_open=True)

    app = create_app(make_settings(), FakeTools(), factory, auth_service=auth_service)
    return TestClient(app), instructions


async def test_voice_session_uses_profile_addressing(ws_memory_sessions, caplog):
    birth_year = datetime.now(timezone.utc).year - 40
    nam = await create_user(
        ws_memory_sessions,
        "nam@example.com",
        name="Nguyễn Văn Nam",
        birth_year=birth_year,
        gender="male",
    )
    auth_service = AuthService(make_settings(), ws_memory_sessions, FakeMailer(), FakeGoogle())
    client, instructions = make_profile_client([TurnComplete()], auth_service)

    with caplog.at_level(logging.INFO, logger="voicebot"):
        with client.websocket_connect("/ws/voice", headers=auth_for(nam.id, "Nguyễn Văn Nam")) as ws:
            assert ws.receive_json() == {"type": "state", "value": "listening"}
            assert ws.receive_json() == {"type": "state", "value": "listening"}
            ws.send_json({"type": "stop"})
            with pytest.raises(WebSocketDisconnect):
                ws.receive_text()

    assert len(instructions) == 1
    assert 'tự xưng là "em"' in instructions[0]
    assert 'gọi người dùng là "anh"' in instructions[0]
    assert '"anh Nam"' in instructions[0]
    start_logs = [
        json.loads(r.message)
        for r in caplog.records
        if r.name == "voicebot" and json.loads(r.message).get("event") == "session_start"
    ]
    assert len(start_logs) == 1
    assert start_logs[0]["address"] == "em/anh"
    assert "birth_year" not in start_logs[0] and "gender" not in start_logs[0]


async def test_voice_session_uses_neutral_addressing_when_profile_missing(ws_memory_sessions, caplog):
    lan = await create_user(ws_memory_sessions, "lan@example.com", name="Lan")
    auth_service = AuthService(make_settings(), ws_memory_sessions, FakeMailer(), FakeGoogle())
    client, instructions = make_profile_client([TurnComplete()], auth_service)

    with caplog.at_level(logging.INFO, logger="voicebot"):
        with client.websocket_connect("/ws/voice", headers=auth_for(lan.id, "Lan")) as ws:
            assert ws.receive_json() == {"type": "state", "value": "listening"}
            assert ws.receive_json() == {"type": "state", "value": "listening"}
            ws.send_json({"type": "stop"})
            with pytest.raises(WebSocketDisconnect):
                ws.receive_text()

    assert len(instructions) == 1
    assert 'tự xưng là "mình"' in instructions[0]
    assert 'gọi người dùng là "bạn"' in instructions[0]
    start_logs = [
        json.loads(r.message)
        for r in caplog.records
        if r.name == "voicebot" and json.loads(r.message).get("event") == "session_start"
    ]
    assert len(start_logs) == 1
    assert start_logs[0]["address"] == "mình/bạn"


def test_voice_session_falls_back_to_neutral_when_profile_load_fails(caplog):
    class BrokenAuth:
        async def get_user(self, user_id):
            raise RuntimeError("db down")

    client, instructions = make_profile_client([TurnComplete()], BrokenAuth())
    with caplog.at_level(logging.INFO, logger="voicebot"):
        with client.websocket_connect("/ws/voice", headers=auth_for(uuid.uuid4(), "Lan")) as ws:
            assert ws.receive_json() == {"type": "state", "value": "listening"}
            assert ws.receive_json() == {"type": "state", "value": "listening"}
            ws.send_json({"type": "stop"})
            with pytest.raises(WebSocketDisconnect):
                ws.receive_text()

    assert 'gọi người dùng là "bạn"' in instructions[0]
    events = [json.loads(r.message) for r in caplog.records if r.name == "voicebot"]
    assert any(e["event"] == "profile_load_failed" and e["error"] == "RuntimeError" for e in events)
    assert any(e["event"] == "session_start" and e["address"] == "mình/bạn" for e in events)


def make_instruction_client(web_search_enabled: bool):
    instructions: list[str] = []

    @asynccontextmanager
    async def factory(instruction: str):
        instructions.append(instruction)
        yield FakeLive([TurnComplete()], hold_open=True)

    app = create_app(make_settings(web_search_enabled=web_search_enabled), FakeTools(), factory)
    return TestClient(app), instructions


@pytest.mark.parametrize("enabled", [True, False])
def test_voice_session_instruction_follows_web_search_flag(enabled):
    client, instructions = make_instruction_client(enabled)
    with client.websocket_connect("/ws/voice", headers=auth()) as ws:
        assert ws.receive_json() == {"type": "state", "value": "listening"}
        assert ws.receive_json() == {"type": "state", "value": "listening"}
        ws.send_json({"type": "stop"})
        with pytest.raises(WebSocketDisconnect):
            ws.receive_text()

    assert len(instructions) == 1
    assert (SYSTEM_PROMPT_WEB in instructions[0]) is enabled
    assert (SYSTEM_PROMPT in instructions[0]) is (not enabled)


@pytest.mark.parametrize("enabled", [True, False])
def test_session_config_adds_google_search_only_when_enabled(enabled):
    cfg = session_config(make_settings(web_search_enabled=enabled), "prompt")
    assert cfg.system_instruction == "prompt"
    assert len(cfg.tools) == (2 if enabled else 1)
    assert any(t.google_search is not None for t in cfg.tools) is enabled
