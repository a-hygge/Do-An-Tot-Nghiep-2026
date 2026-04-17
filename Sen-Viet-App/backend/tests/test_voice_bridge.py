import json
import logging
import types

from app.live import (
    AudioOut,
    GoAway,
    InputTranscript,
    Interrupted,
    OutputTranscript,
    ToolCall,
    TurnComplete,
    UserActivity,
    WebSearch,
)
from app.prompts import FORGET_MEMORY_TOOL, SAVE_MEMORY_TOOL, TOOL_NAME
from app.voice_bridge import MSG_SESSION_EXPIRED, MSG_UPSTREAM_CLOSED, EndReason, run_bridge
from tests.fakes import FakeApp, FakeLive, FakeTools

LISTENING = {"type": "state", "value": "listening"}
SPEAKING = {"type": "state", "value": "speaking"}
SEARCHING = {"type": "state", "value": "searching"}
UPSTREAM_ERROR = {"type": "error", "code": "upstream_closed", "message": MSG_UPSTREAM_CLOSED}


async def test_routes_audio_transcripts_and_states():
    live = FakeLive([
        InputTranscript("Thủ đô là gì", True),
        AudioOut(b"a1"),
        OutputTranscript("Hà Nội", False),
        AudioOut(b"a2"),
        TurnComplete(),
    ])
    app = FakeApp()

    reason = await run_bridge(app, live, FakeTools(), "s1")

    assert reason is EndReason.UPSTREAM_CLOSED
    assert app.audio == [b"a1", b"a2"]
    assert app.events == [
        LISTENING,
        {"type": "transcript", "role": "user", "text": "Thủ đô là gì", "final": True},
        SPEAKING,
        {"type": "transcript", "role": "bot", "text": "Hà Nội", "final": False},
        LISTENING,
        UPSTREAM_ERROR,
    ]


async def test_interrupted_is_forwarded_and_resets_speaking():
    app = FakeApp()
    await run_bridge(app, FakeLive([AudioOut(b"a1"), Interrupted(), AudioOut(b"a2")]), FakeTools(), "s1")
    assert app.events == [LISTENING, SPEAKING, {"type": "interrupted"}, SPEAKING, UPSTREAM_ERROR]


async def test_tool_call_runs_retriever_and_responds():
    live = FakeLive([ToolCall("c1", TOOL_NAME, {"query": "Thủ đô Việt Nam?"})])
    tools = FakeTools()
    app = FakeApp()

    await run_bridge(app, live, tools, "s1")

    assert app.events[:2] == [LISTENING, SEARCHING]
    assert tools.queries == ["Thủ đô Việt Nam?"]
    assert live.tool_responses == [("c1", TOOL_NAME, tools.result.payload)]


async def test_unknown_tool_gets_error_response():
    live = FakeLive([ToolCall("c2", "other_tool", {})])
    tools = FakeTools()

    await run_bridge(FakeApp(), live, tools, "s1")

    assert tools.queries == []
    assert live.tool_responses == [("c2", "other_tool", {"error": "unknown tool: other_tool"})]


async def test_go_away_ends_session():
    app = FakeApp()
    reason = await run_bridge(app, FakeLive([GoAway()], hold_open=True), FakeTools(), "s1")
    assert reason is EndReason.SESSION_EXPIRED
    assert app.events == [LISTENING, {"type": "error", "code": "session_expired", "message": MSG_SESSION_EXPIRED}]


async def test_uplink_forwards_audio_until_stop():
    live = FakeLive(hold_open=True)
    app = FakeApp([b"pcm1", {"type": "ping"}, b"", b"pcm2", {"type": "stop"}])

    reason = await run_bridge(app, live, FakeTools(), "s1")

    assert reason is EndReason.APP_STOP
    assert live.sent_audio == [b"pcm1", b"pcm2"]


async def test_app_disconnect_ends_session():
    reason = await run_bridge(FakeApp([None]), FakeLive(hold_open=True), FakeTools(), "s1")
    assert reason is EndReason.APP_DISCONNECT


async def test_upstream_error_is_reported():
    app = FakeApp()
    reason = await run_bridge(app, FakeLive([TurnComplete()], error=RuntimeError("1006")), FakeTools(), "s1")
    assert reason is EndReason.UPSTREAM_CLOSED
    assert app.events[-1] == UPSTREAM_ERROR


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


class FakeMemoryRunner:
    def __init__(self, reply: dict | None = None) -> None:
        self.reply = reply or {"status": "saved", "id": 7}
        self.calls: list[tuple[str, dict]] = []

    async def run(self, name: str, args: dict) -> dict:
        self.calls.append((name, dict(args)))
        return self.reply


async def test_memory_tool_calls_route_to_runner_without_searching_state():
    live = FakeLive([
        ToolCall("m1", SAVE_MEMORY_TOOL, {"content": "Quê ở Huế"}),
        ToolCall("m2", FORGET_MEMORY_TOOL, {"memory_id": 7}),
        ToolCall("c1", TOOL_NAME, {"query": "Huế có gì?"}),
    ])
    app = FakeApp()
    tools = FakeTools()
    memory = FakeMemoryRunner({"status": "saved", "id": 7})

    await run_bridge(app, live, tools, "s1", memory=memory)

    assert memory.calls == [
        (SAVE_MEMORY_TOOL, {"content": "Quê ở Huế"}),
        (FORGET_MEMORY_TOOL, {"memory_id": 7}),
    ]
    assert live.tool_responses == [
        ("m1", SAVE_MEMORY_TOOL, {"status": "saved", "id": 7}),
        ("m2", FORGET_MEMORY_TOOL, {"status": "saved", "id": 7}),
        ("c1", TOOL_NAME, tools.result.payload),
    ]
    # Chỉ một lần searching cho search_culture_kb, không phát cho tool ghi nhớ.
    assert app.events.count(SEARCHING) == 1


async def test_memory_tool_without_runner_responds_error_without_searching_state():
    live = FakeLive([ToolCall("m1", SAVE_MEMORY_TOOL, {"content": "Quê ở Huế"})])
    app = FakeApp()

    await run_bridge(app, live, FakeTools(), "s1")

    assert SEARCHING not in app.events
    assert live.tool_responses == [("m1", SAVE_MEMORY_TOOL, {"status": "error"})]


async def test_uplink_saves_debug_audio_when_env_set(monkeypatch, tmp_path):
    out_dir = tmp_path / "debug_audio"
    monkeypatch.setenv("DEBUG_AUDIO_DIR", str(out_dir))
    live = FakeLive(hold_open=True)
    app = FakeApp([b"\x01\x02\x03\x04", {"type": "ping"}, b"", b"\x05\x06", {"type": "stop"}])

    reason = await run_bridge(app, live, FakeTools(), "s1")

    assert reason is EndReason.APP_STOP
    assert live.sent_audio == [b"\x01\x02\x03\x04", b"\x05\x06"]
    files = list(out_dir.glob("in-*.pcm"))
    assert len(files) == 1
    assert files[0].read_bytes() == b"\x01\x02\x03\x04\x05\x06"


async def test_uplink_does_not_create_debug_audio_when_env_unset(monkeypatch, tmp_path):
    monkeypatch.delenv("DEBUG_AUDIO_DIR", raising=False)
    monkeypatch.chdir(tmp_path)
    live = FakeLive(hold_open=True)
    app = FakeApp([b"\x01\x02", {"type": "stop"}])

    reason = await run_bridge(app, live, FakeTools(), "s1")

    assert reason is EndReason.APP_STOP
    assert live.sent_audio == [b"\x01\x02"]
    assert list(tmp_path.iterdir()) == []


async def test_uplink_ignores_debug_audio_os_error(monkeypatch, tmp_path):
    blocker = tmp_path / "not_a_dir"
    blocker.write_bytes(b"x")
    monkeypatch.setenv("DEBUG_AUDIO_DIR", str(blocker))
    live = FakeLive(hold_open=True)
    app = FakeApp([b"pcm1", b"pcm2", {"type": "stop"}])

    reason = await run_bridge(app, live, FakeTools(), "s1")

    assert reason is EndReason.APP_STOP
    assert live.sent_audio == [b"pcm1", b"pcm2"]


async def test_text_message_is_sent_to_live_and_echoed_as_user_transcript():
    live = FakeLive(hold_open=True)
    app = FakeApp([{"type": "text", "text": "  Tết   Nguyên Đán là gì?  "}, {"type": "stop"}])
    recorder = FakeRecorder()

    reason = await run_bridge(app, live, FakeTools(), "s1", recorder=recorder)

    assert reason is EndReason.APP_STOP
    assert live.sent_text == ["Tết Nguyên Đán là gì?"]
    assert {"type": "transcript", "role": "user", "text": "Tết Nguyên Đán là gì?", "final": True} in app.events
    assert recorder.events == [InputTranscript("Tết Nguyên Đán là gì?", True)]


async def test_text_message_ignores_empty_and_non_string_and_truncates_long_text():
    live = FakeLive(hold_open=True)
    app = FakeApp([
        {"type": "text", "text": "   "},
        {"type": "text"},
        {"type": "text", "text": 123},
        {"type": "text", "text": "a" * 600},
        {"type": "stop"},
    ])

    reason = await run_bridge(app, live, FakeTools(), "s1")

    assert reason is EndReason.APP_STOP
    assert live.sent_text == ["a" * 500]


def _first_audio_logs(caplog) -> list[dict]:
    rows = []
    for record in caplog.records:
        try:
            row = json.loads(record.getMessage())
        except ValueError:
            continue
        if row.get("event") == "first_audio":
            rows.append(row)
    return rows


def _fake_clock(monkeypatch, values: list[float]) -> None:
    ticks = iter(values)
    monkeypatch.setattr(
        "app.voice_bridge.time", types.SimpleNamespace(perf_counter=lambda: next(ticks), time=lambda: 0.0)
    )


async def test_first_audio_is_measured_from_the_end_of_speech(monkeypatch, caplog):
    caplog.set_level(logging.INFO, logger="voicebot")
    # khung âm thanh đầu tới lúc 100.0; ACTIVITY_END (offset 2.0 s) tới lúc 103.0; âm thanh bot đầu tiên lúc 103.5
    _fake_clock(monkeypatch, [100.0, 103.0, 103.5])
    live = FakeLive([UserActivity("end", 2.0), AudioOut(b"a1")])
    app = FakeApp([b"pcm1"])

    await run_bridge(app, live, FakeTools(), "s1")

    [row] = _first_audio_logs(caplog)
    assert row["source"] == "voice"
    assert row["latency_ms"] == 2200.0   # 103.5 - (100.0 + 2.0 - 0.7)
    assert row["after_vad_ms"] == 500.0  # 103.5 - 103.0


async def test_first_audio_for_text_questions_is_measured_from_the_send(monkeypatch, caplog):
    caplog.set_level(logging.INFO, logger="voicebot")
    _fake_clock(monkeypatch, [50.0, 50.8])
    live = FakeLive([AudioOut(b"a1")])
    app = FakeApp([{"type": "text", "text": "Tết là gì?"}])

    await run_bridge(app, live, FakeTools(), "s1")

    [row] = _first_audio_logs(caplog)
    assert row["source"] == "text"
    assert row["latency_ms"] == 800.0
    assert row["after_vad_ms"] is None


async def test_no_first_audio_log_without_a_start_mark(monkeypatch, caplog):
    caplog.set_level(logging.INFO, logger="voicebot")
    _fake_clock(monkeypatch, [1.0, 2.0, 3.0])
    live = FakeLive([AudioOut(b"a1")])

    await run_bridge(FakeApp(), live, FakeTools(), "s1")

    assert _first_audio_logs(caplog) == []


def _logs(caplog, event: str) -> list[dict]:
    rows = []
    for record in caplog.records:
        try:
            row = json.loads(record.getMessage())
        except ValueError:
            continue
        if row.get("event") == event:
            rows.append(row)
    return rows


async def test_web_search_is_logged_once_per_turn_with_merged_queries(caplog):
    caplog.set_level(logging.INFO, logger="voicebot")
    live = FakeLive([WebSearch(("a", "b")), WebSearch(("b", "c")), TurnComplete()])
    app = FakeApp()

    await run_bridge(app, live, FakeTools(), "s1")

    [row] = _logs(caplog, "web_search")
    assert row["session_id"] == "s1"
    assert row["queries"] == ["a", "b", "c"]
    # không có gì mới cho app: chỉ trạng thái và lỗi đóng như thường
    assert app.events == [LISTENING, LISTENING, UPSTREAM_ERROR]


async def test_no_web_search_log_without_the_event(caplog):
    caplog.set_level(logging.INFO, logger="voicebot")
    await run_bridge(FakeApp(), FakeLive([AudioOut(b"a1"), TurnComplete()]), FakeTools(), "s1")
    assert _logs(caplog, "web_search") == []


async def test_each_turn_logs_its_own_web_search(caplog):
    caplog.set_level(logging.INFO, logger="voicebot")
    live = FakeLive([WebSearch(("q1",)), TurnComplete(), WebSearch(("q2",)), TurnComplete()])

    await run_bridge(FakeApp(), live, FakeTools(), "s1")

    assert [r["queries"] for r in _logs(caplog, "web_search")] == [["q1"], ["q2"]]


async def test_web_search_is_logged_when_the_turn_is_interrupted(caplog):
    caplog.set_level(logging.INFO, logger="voicebot")
    live = FakeLive([WebSearch(("q1",)), Interrupted(), AudioOut(b"a1"), TurnComplete()])

    await run_bridge(FakeApp(), live, FakeTools(), "s1")

    assert [r["queries"] for r in _logs(caplog, "web_search")] == [["q1"]]


async def test_web_search_without_queries_is_logged_with_empty_list(caplog):
    caplog.set_level(logging.INFO, logger="voicebot")

    await run_bridge(FakeApp(), FakeLive([WebSearch(()), TurnComplete()]), FakeTools(), "s1")

    assert [r["queries"] for r in _logs(caplog, "web_search")] == [[]]


async def test_web_search_is_flushed_when_the_stream_ends_without_turn_complete(caplog):
    caplog.set_level(logging.INFO, logger="voicebot")

    await run_bridge(FakeApp(), FakeLive([WebSearch(("q1",))]), FakeTools(), "s1")

    assert [r["queries"] for r in _logs(caplog, "web_search")] == [["q1"]]


async def test_web_search_is_flushed_on_go_away(caplog):
    caplog.set_level(logging.INFO, logger="voicebot")

    await run_bridge(FakeApp(), FakeLive([WebSearch(("q1",)), GoAway()], hold_open=True), FakeTools(), "s1")

    assert [r["queries"] for r in _logs(caplog, "web_search")] == [["q1"]]
