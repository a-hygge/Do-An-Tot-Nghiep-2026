from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Protocol

from google import genai
from google.genai import types

from app.prompts import (
    FORGET_MEMORY_DECLARATION,
    SAVE_MEMORY_DECLARATION,
    SYSTEM_PROMPT,
    TOOL_DECLARATION,
)

INPUT_MIME = "audio/pcm;rate=16000"
# LOW tránh tiếng bot rò vào mic bị coi là người dùng mở lời (tự ngắt); đệm 200 ms bù cho việc bắt đầu muộn.
VAD_PREFIX_PADDING_MS = 200
VAD_SILENCE_MS = 700
# Khóa vi-VN vì bộ phiên âm tự đoán hay nhầm ngôn ngữ.
TRANSCRIPTION_LANGUAGES = ["vi-VN"]


@dataclass(frozen=True)
class AudioOut:
    data: bytes


@dataclass(frozen=True)
class InputTranscript:
    text: str
    finished: bool


@dataclass(frozen=True)
class OutputTranscript:
    text: str
    finished: bool


@dataclass(frozen=True)
class Interrupted:
    pass


@dataclass(frozen=True)
class TurnComplete:
    pass


@dataclass(frozen=True)
class ToolCall:
    call_id: str
    name: str
    args: dict = field(default_factory=dict)


@dataclass(frozen=True)
class GoAway:
    pass


@dataclass(frozen=True)
class UserActivity:
    """Tín hiệu VAD của Gemini: người dùng bắt đầu ("start") hoặc ngừng ("end") nói.

    Với ACTIVITY_END, `offset_s` là thời điểm VAD quyết định hết lời — đến sau lúc
    ngừng nói thật khoảng `VAD_SILENCE_MS`."""

    kind: str
    offset_s: float | None  # thời điểm trong luồng âm thanh (giây, tính từ khung đầu tiên); None nếu server không gửi


@dataclass(frozen=True)
class WebSearch:
    """Gemini vừa dùng Google Search để trả lời (có `grounding_metadata` trong server_content)."""

    queries: tuple[str, ...] = ()


def parse_audio_offset(raw: str | None) -> float | None:
    """'2.840s' -> 2.84; sai định dạng -> None."""
    if not raw or not raw.endswith("s"):
        return None
    try:
        return float(raw[:-1])
    except ValueError:
        return None


LiveEvent = (
    AudioOut | InputTranscript | OutputTranscript | Interrupted | TurnComplete | ToolCall | GoAway | UserActivity | WebSearch
)


class LiveSession(Protocol):
    async def send_audio(self, pcm16k: bytes) -> None: ...
    async def send_text(self, text: str) -> None: ...
    async def send_tool_response(self, call_id: str, name: str, payload: dict) -> None: ...
    def events(self) -> AsyncIterator[LiveEvent]: ...


def translate(msg: types.LiveServerMessage) -> list[LiveEvent]:
    """Chuyển một LiveServerMessage của SDK thành các LiveEvent nội bộ."""
    events: list[LiveEvent] = []
    sc = msg.server_content
    if sc is not None:
        if sc.interrupted:
            events.append(Interrupted())
        if sc.model_turn and sc.model_turn.parts:
            for part in sc.model_turn.parts:
                if part.inline_data and part.inline_data.data:
                    events.append(AudioOut(part.inline_data.data))
        if sc.input_transcription and (sc.input_transcription.text or sc.input_transcription.finished):
            events.append(InputTranscript(sc.input_transcription.text or "", bool(sc.input_transcription.finished)))
        if sc.output_transcription and (sc.output_transcription.text or sc.output_transcription.finished):
            events.append(OutputTranscript(sc.output_transcription.text or "", bool(sc.output_transcription.finished)))
        metadata = sc.grounding_metadata
        if metadata is not None:
            queries = tuple(q for q in (metadata.web_search_queries or []) if q)
            if queries or metadata.grounding_chunks:
                events.append(WebSearch(queries))
        if sc.turn_complete:
            events.append(TurnComplete())
    activity = msg.voice_activity
    if activity is not None:
        kind = {
            types.VoiceActivityType.ACTIVITY_START: "start",
            types.VoiceActivityType.ACTIVITY_END: "end",
        }.get(activity.voice_activity_type)
        if kind is not None:
            events.append(UserActivity(kind, parse_audio_offset(activity.audio_offset)))
    if msg.tool_call and msg.tool_call.function_calls:
        for fc in msg.tool_call.function_calls:
            events.append(ToolCall(fc.id or "", fc.name or "", dict(fc.args or {})))
    if msg.go_away is not None:
        events.append(GoAway())
    return events


class GeminiLiveSession:
    """Adapter quanh google.genai AsyncSession."""

    def __init__(self, session) -> None:
        self._session = session

    async def send_audio(self, pcm16k: bytes) -> None:
        await self._session.send_realtime_input(audio=types.Blob(data=pcm16k, mime_type=INPUT_MIME))

    async def send_text(self, text: str) -> None:
        await self._session.send_realtime_input(text=text)

    async def send_tool_response(self, call_id: str, name: str, payload: dict) -> None:
        response = types.FunctionResponse(id=call_id, name=name, response=payload)
        await self._session.send_tool_response(function_responses=[response])

    async def events(self) -> AsyncIterator[LiveEvent]:
        # receive() kết thúc sau mỗi lượt, nên gọi lại liên tục.
        # Kết nối đóng thì SDK ném APIError; lỗi đó được để lan ra ngoài.
        while True:
            got_any = False
            async for msg in self._session.receive():
                got_any = True
                for event in translate(msg):
                    yield event
            if not got_any:
                return


def build_live_config(
    voice: str, system_instruction: str = SYSTEM_PROMPT, web_search: bool = False
) -> types.LiveConnectConfig:
    tools = [
        types.Tool(
            function_declarations=[
                types.FunctionDeclaration(**TOOL_DECLARATION),
                types.FunctionDeclaration(**SAVE_MEMORY_DECLARATION),
                types.FunctionDeclaration(**FORGET_MEMORY_DECLARATION),
            ]
        )
    ]
    if web_search:
        tools.append(types.Tool(google_search=types.GoogleSearch()))
    return types.LiveConnectConfig(
        response_modalities=[types.Modality.AUDIO],
        speech_config=types.SpeechConfig(
            voice_config=types.VoiceConfig(prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice))
        ),
        system_instruction=system_instruction,
        tools=tools,
        input_audio_transcription=types.AudioTranscriptionConfig(language_codes=list(TRANSCRIPTION_LANGUAGES)),
        output_audio_transcription=types.AudioTranscriptionConfig(),
        realtime_input_config=types.RealtimeInputConfig(
            automatic_activity_detection=types.AutomaticActivityDetection(
                start_of_speech_sensitivity=types.StartSensitivity.START_SENSITIVITY_LOW,
                end_of_speech_sensitivity=types.EndSensitivity.END_SENSITIVITY_HIGH,
                prefix_padding_ms=VAD_PREFIX_PADDING_MS,
                silence_duration_ms=VAD_SILENCE_MS,
            )
        ),
        context_window_compression=types.ContextWindowCompressionConfig(sliding_window=types.SlidingWindow()),
    )


@asynccontextmanager
async def gemini_live_session(
    client: genai.Client, model: str, config: types.LiveConnectConfig
) -> AsyncIterator[LiveSession]:
    async with client.aio.live.connect(model=model, config=config) as session:
        yield GeminiLiveSession(session)
