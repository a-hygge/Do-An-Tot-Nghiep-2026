import pytest
from google.genai import types

from app.live import (
    AudioOut,
    GeminiLiveSession,
    GoAway,
    InputTranscript,
    Interrupted,
    OutputTranscript,
    ToolCall,
    TurnComplete,
    UserActivity,
    WebSearch,
    build_live_config,
    parse_audio_offset,
    translate,
)
from app.prompts import FORGET_MEMORY_TOOL, SAVE_MEMORY_TOOL, SYSTEM_PROMPT, TOOL_NAME


def content(**kwargs) -> types.LiveServerMessage:
    return types.LiveServerMessage(server_content=types.LiveServerContent(**kwargs))


def test_translate_audio_parts():
    msg = content(model_turn=types.Content(parts=[
        types.Part(inline_data=types.Blob(data=b"pcm1", mime_type="audio/pcm;rate=24000")),
        types.Part(inline_data=types.Blob(data=b"pcm2", mime_type="audio/pcm;rate=24000")),
    ]))
    assert translate(msg) == [AudioOut(b"pcm1"), AudioOut(b"pcm2")]


def test_translate_transcriptions():
    msg = content(
        input_transcription=types.Transcription(text="xin chào", finished=True),
        output_transcription=types.Transcription(text="chào bạn"),
    )
    assert translate(msg) == [InputTranscript("xin chào", True), OutputTranscript("chào bạn", False)]


def test_translate_interrupted_and_turn_complete():
    assert translate(content(interrupted=True, turn_complete=True)) == [Interrupted(), TurnComplete()]


def test_translate_tool_call_and_go_away():
    msg = types.LiveServerMessage(
        tool_call=types.LiveServerToolCall(function_calls=[
            types.FunctionCall(id="c1", name=TOOL_NAME, args={"query": "Thủ đô?"}),
        ]),
        go_away=types.LiveServerGoAway(),
    )
    assert translate(msg) == [ToolCall("c1", TOOL_NAME, {"query": "Thủ đô?"}), GoAway()]


def test_translate_empty_message():
    assert translate(types.LiveServerMessage()) == []


def test_parse_audio_offset():
    assert parse_audio_offset("2.840s") == 2.84
    assert parse_audio_offset("0s") == 0.0
    assert parse_audio_offset(None) is None
    assert parse_audio_offset("abc") is None
    assert parse_audio_offset("12ms") is None


def test_translate_voice_activity():
    start = types.LiveServerMessage(
        voice_activity=types.VoiceActivity(
            voice_activity_type=types.VoiceActivityType.ACTIVITY_START, audio_offset="0.400s"
        )
    )
    end = types.LiveServerMessage(
        voice_activity=types.VoiceActivity(
            voice_activity_type=types.VoiceActivityType.ACTIVITY_END, audio_offset="2.840s"
        )
    )
    unspecified = types.LiveServerMessage(
        voice_activity=types.VoiceActivity(voice_activity_type=types.VoiceActivityType.TYPE_UNSPECIFIED)
    )
    assert translate(start) == [UserActivity("start", 0.4)]
    assert translate(end) == [UserActivity("end", 2.84)]
    assert translate(unspecified) == []


def test_build_live_config():
    cfg = build_live_config(voice="Kore")
    assert cfg.response_modalities == [types.Modality.AUDIO]
    assert cfg.speech_config.voice_config.prebuilt_voice_config.voice_name == "Kore"
    assert SYSTEM_PROMPT in str(cfg.system_instruction)
    decls = {d.name: d for d in cfg.tools[0].function_declarations}
    assert set(decls) == {TOOL_NAME, SAVE_MEMORY_TOOL, FORGET_MEMORY_TOOL}
    assert decls[TOOL_NAME].behavior == types.Behavior.BLOCKING
    assert decls[SAVE_MEMORY_TOOL].behavior == types.Behavior.BLOCKING
    assert decls[FORGET_MEMORY_TOOL].behavior == types.Behavior.BLOCKING
    assert cfg.input_audio_transcription is not None
    assert cfg.input_audio_transcription.language_codes == ["vi-VN"]
    assert cfg.output_audio_transcription is not None
    aad = cfg.realtime_input_config.automatic_activity_detection
    assert aad.start_of_speech_sensitivity == types.StartSensitivity.START_SENSITIVITY_LOW
    assert aad.end_of_speech_sensitivity == types.EndSensitivity.END_SENSITIVITY_HIGH
    assert aad.prefix_padding_ms == 200
    assert aad.silence_duration_ms == 700
    assert cfg.context_window_compression.sliding_window is not None
    # Không hỗ trợ trên gemini-3.8-live:
    assert cfg.thinking_config is None
    assert cfg.enable_affective_dialog is None
    assert cfg.proactivity is None


def test_build_live_config_uses_custom_system_instruction():
    cfg = build_live_config(voice="Kore", system_instruction="Custom prompt cho Lan")
    assert cfg.system_instruction == "Custom prompt cho Lan"


class FakeSdkSession:
    def __init__(self, turns: list[list[types.LiveServerMessage]], error: Exception | None = None) -> None:
        self.turns = list(turns)
        self.error = error
        self.realtime: list[dict] = []
        self.tool_responses: list = []

    async def send_realtime_input(self, **kwargs):
        self.realtime.append(kwargs)

    async def send_tool_response(self, *, function_responses):
        self.tool_responses.append(function_responses)

    async def receive(self):
        if self.turns:
            for msg in self.turns.pop(0):
                yield msg
            return
        if self.error:
            raise self.error


async def test_session_events_span_turns_and_propagate_close_error():
    sdk = FakeSdkSession(
        turns=[[content(turn_complete=True)], [content(interrupted=True)]],
        error=RuntimeError("1006 closed"),
    )
    seen = []
    with pytest.raises(RuntimeError, match="1006"):
        async for event in GeminiLiveSession(sdk).events():
            seen.append(event)
    assert seen == [TurnComplete(), Interrupted()]


async def test_session_events_stop_when_receive_yields_nothing():
    sdk = FakeSdkSession(turns=[[content(turn_complete=True)]])
    seen = [e async for e in GeminiLiveSession(sdk).events()]
    assert seen == [TurnComplete()]


async def test_session_send_audio_and_tool_response():
    sdk = FakeSdkSession(turns=[])
    session = GeminiLiveSession(sdk)

    await session.send_audio(b"\x01\x02")
    await session.send_tool_response("c1", TOOL_NAME, {"results": []})

    blob = sdk.realtime[0]["audio"]
    assert blob.data == b"\x01\x02" and blob.mime_type == "audio/pcm;rate=16000"
    [response] = sdk.tool_responses[0]
    assert (response.id, response.name, response.response) == ("c1", TOOL_NAME, {"results": []})
    assert response.scheduling is None


async def test_session_send_text():
    sdk = FakeSdkSession(turns=[])
    session = GeminiLiveSession(sdk)

    await session.send_text("Tết Nguyên Đán có ý nghĩa gì?")

    assert sdk.realtime == [{"text": "Tết Nguyên Đán có ý nghĩa gì?"}]


def test_translate_grounding_metadata_emits_web_search():
    msg = content(grounding_metadata=types.GroundingMetadata(web_search_queries=["giá vàng", ""]))
    assert translate(msg) == [WebSearch(("giá vàng",))]


def test_translate_grounding_chunks_without_queries_still_emits_web_search():
    chunk = types.GroundingChunk(web=types.GroundingChunkWeb(uri="https://example.com", title="t"))
    msg = content(grounding_metadata=types.GroundingMetadata(grounding_chunks=[chunk]))
    assert translate(msg) == [WebSearch(())]


def test_translate_empty_grounding_metadata_is_ignored():
    assert translate(content(grounding_metadata=types.GroundingMetadata())) == []


def test_translate_web_search_comes_before_turn_complete():
    msg = content(grounding_metadata=types.GroundingMetadata(web_search_queries=["q"]), turn_complete=True)
    assert translate(msg) == [WebSearch(("q",)), TurnComplete()]


def test_build_live_config_adds_google_search_only_when_enabled():
    off = build_live_config(voice="Kore")
    assert len(off.tools) == 1
    assert off.tools[0].google_search is None

    on = build_live_config(voice="Kore", web_search=True)
    assert len(on.tools) == 2
    assert on.tools[1].google_search is not None
    assert on.tools[1].function_declarations is None
    assert {d.name for d in on.tools[0].function_declarations} == {TOOL_NAME, SAVE_MEMORY_TOOL, FORGET_MEMORY_TOOL}
