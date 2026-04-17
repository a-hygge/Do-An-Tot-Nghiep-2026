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


def test_web_search_event_is_ignored_by_the_assembler():
    from app.live import WebSearch

    assert TurnAssembler().feed(WebSearch(("q",))) == []
