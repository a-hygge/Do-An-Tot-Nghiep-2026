import asyncio
import os
import time
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import BinaryIO, Protocol

from app.live import (
    VAD_SILENCE_MS,
    AudioOut,
    GoAway,
    InputTranscript,
    Interrupted,
    LiveEvent,
    LiveSession,
    OutputTranscript,
    ToolCall,
    TurnComplete,
    UserActivity,
    WebSearch,
)
from app.logs import log_event
from app.prompts import FORGET_MEMORY_TOOL, SAVE_MEMORY_TOOL, TOOL_NAME
from app.retriever import ToolRunner

MSG_UPSTREAM_CLOSED = "Mất kết nối tới máy chủ AI. Hãy bấm Thử lại."
MSG_SESSION_EXPIRED = "Phiên trò chuyện đã hết hạn. Hãy bấm Thử lại."

MAX_TEXT_CHARS = 500


def normalize_text(raw: object) -> str:
    """Câu hỏi gõ từ chip gợi ý: gộp khoảng trắng, cắt tối đa 500 ký tự; không phải chuỗi thì coi như rỗng."""
    if not isinstance(raw, str):
        return ""
    return " ".join(raw.split())[:MAX_TEXT_CHARS]


class AppChannel(Protocol):
    async def receive(self) -> bytes | dict | None: ...  # None = app đã ngắt kết nối
    async def send_audio(self, data: bytes) -> None: ...
    async def send_event(self, event: dict) -> None: ...


class TranscriptSink(Protocol):
    """Nơi nhận mọi LiveEvent của phiên (TranscriptRecorder). record() không được chặn và không được ném lỗi."""

    def record(self, event: LiveEvent) -> None: ...


class MemoryToolRunner(Protocol):
    async def run(self, name: str, args: dict) -> dict: ...


class EndReason(str, Enum):
    APP_STOP = "app_stop"
    APP_DISCONNECT = "app_disconnect"
    UPSTREAM_CLOSED = "upstream_closed"
    SESSION_EXPIRED = "session_expired"


@dataclass
class _Timing:
    """Mốc thời gian dùng chung giữa uplink và downlink để đo độ trễ (giây, theo `time.perf_counter`)."""

    stream_start: float | None = None  # lúc khung âm thanh đầu tiên của app tới server
    text_sent_at: float | None = None  # lúc câu hỏi dạng chữ (chip gợi ý) được gửi cho Gemini


def error_event(code: str, message: str) -> dict:
    return {"type": "error", "code": code, "message": message}


def _state(value: str) -> dict:
    return {"type": "state", "value": value}


async def run_bridge(
    app: AppChannel,
    live: LiveSession,
    tools: ToolRunner,
    session_id: str,
    recorder: TranscriptSink | None = None,
    memory: MemoryToolRunner | None = None,
) -> EndReason:
    """Chạy uplink và downlink song song; phía nào kết thúc trước thì kết thúc phiên."""
    await app.send_event(_state("listening"))
    timing = _Timing()
    uplink = asyncio.create_task(_uplink(app, live, recorder, timing), name="uplink")
    downlink = asyncio.create_task(
        _Downlink(app, live, tools, session_id, recorder, memory, timing).run(), name="downlink"
    )
    done, pending = await asyncio.wait({uplink, downlink}, return_when=asyncio.FIRST_COMPLETED)
    for task in pending:
        task.cancel()
    await asyncio.gather(*pending, return_exceptions=True)
    finished = done.pop()
    try:
        return finished.result()
    except Exception as exc:
        log_event("bridge_error", session_id=session_id, task=finished.get_name(), error=f"{type(exc).__name__}: {exc}")
        await app.send_event(error_event("upstream_closed", MSG_UPSTREAM_CLOSED))
        return EndReason.UPSTREAM_CLOSED


async def _uplink(
    app: AppChannel, live: LiveSession, recorder: TranscriptSink | None, timing: _Timing
) -> EndReason:
    # chẩn đoán lỗi nghe nhầm, chỉ bật khi đặt DEBUG_AUDIO_DIR
    debug_file: BinaryIO | None = None
    debug_dir = os.environ.get("DEBUG_AUDIO_DIR", "").strip()
    if debug_dir:
        try:
            path = Path(debug_dir)
            path.mkdir(parents=True, exist_ok=True)
            debug_file = open(path / f"in-{int(time.time() * 1000)}.pcm", "wb")
        except OSError:
            debug_file = None
    try:
        while True:
            message = await app.receive()
            if message is None:
                return EndReason.APP_DISCONNECT
            if isinstance(message, bytes):
                if message:
                    if timing.stream_start is None:
                        timing.stream_start = time.perf_counter()
                    if debug_file is not None:
                        try:
                            debug_file.write(message)
                        except OSError:
                            try:
                                debug_file.close()
                            except OSError:
                                pass
                            debug_file = None
                    await live.send_audio(message)
            elif message.get("type") == "stop":
                return EndReason.APP_STOP
            elif message.get("type") == "text":
                text = normalize_text(message.get("text"))
                if text:
                    timing.text_sent_at = time.perf_counter()
                    await live.send_text(text)
                    if recorder is not None:
                        recorder.record(InputTranscript(text, True))
                    await app.send_event({"type": "transcript", "role": "user", "text": text, "final": True})
    finally:
        if debug_file is not None:
            try:
                debug_file.close()
            except OSError:
                pass


class _Downlink:
    def __init__(
        self,
        app: AppChannel,
        live: LiveSession,
        tools: ToolRunner,
        session_id: str,
        recorder: TranscriptSink | None = None,
        memory: MemoryToolRunner | None = None,
        timing: _Timing | None = None,
    ) -> None:
        self._app = app
        self._live = live
        self._tools = tools
        self._session_id = session_id
        self._recorder = recorder
        self._memory = memory
        self._timing = timing or _Timing()
        self._speaking = False
        self._speech_end_at: float | None = None  # lúc người dùng ngừng nói (theo đồng hồ server)
        self._vad_end_at: float | None = None  # lúc nhận ACTIVITY_END
        self._web_queries: list[str] | None = None  # None = lượt này chưa dùng Google Search

    async def run(self) -> EndReason:
        async for event in self._live.events():
            if self._recorder is not None:
                self._recorder.record(event)
            match event:
                case AudioOut(data=data):
                    await self._on_audio(data)
                case InputTranscript(text=text, finished=finished):
                    await self._app.send_event({"type": "transcript", "role": "user", "text": text, "final": finished})
                case OutputTranscript(text=text, finished=finished):
                    await self._app.send_event({"type": "transcript", "role": "bot", "text": text, "final": finished})
                case Interrupted():
                    self._flush_web_search()
                    self._speaking = False
                    await self._app.send_event({"type": "interrupted"})
                case TurnComplete():
                    self._flush_web_search()
                    self._speaking = False
                    await self._app.send_event(_state("listening"))
                case WebSearch(queries=queries):
                    self._on_web_search(queries)
                case UserActivity(kind="end", offset_s=offset):
                    now = time.perf_counter()
                    self._vad_end_at = now
                    start = self._timing.stream_start
                    self._speech_end_at = (
                        start + offset - VAD_SILENCE_MS / 1000 if start is not None and offset is not None else now
                    )
                case ToolCall():
                    await self._on_tool_call(event)
                case GoAway():
                    self._flush_web_search()
                    await self._app.send_event(error_event("session_expired", MSG_SESSION_EXPIRED))
                    return EndReason.SESSION_EXPIRED
        self._flush_web_search()
        await self._app.send_event(error_event("upstream_closed", MSG_UPSTREAM_CLOSED))
        return EndReason.UPSTREAM_CLOSED

    def _on_web_search(self, queries: tuple[str, ...]) -> None:
        if self._web_queries is None:
            self._web_queries = []
        for query in queries:
            if query not in self._web_queries:
                self._web_queries.append(query)

    def _flush_web_search(self) -> None:
        """Ghi một dòng log cho mỗi lượt có dùng Google Search (metadata có thể đến nhiều tin trong một lượt)."""
        if self._web_queries is None:
            return
        log_event("web_search", session_id=self._session_id, queries=self._web_queries)
        self._web_queries = None

    async def _on_audio(self, data: bytes) -> None:
        if not self._speaking:
            self._speaking = True
            await self._app.send_event(_state("speaking"))
            self._log_first_audio()
        await self._app.send_audio(data)

    def _log_first_audio(self) -> None:
        """`latency_ms`: từ lúc người dùng ngừng nói thật (hoặc lúc gửi câu hỏi chữ) tới âm thanh bot đầu tiên
        (với giọng nói đã trừ `VAD_SILENCE_MS` vì ACTIVITY_END đến sau lúc ngừng nói thật khoảng này);
        `after_vad_ms`: từ lúc nhận ACTIVITY_END tới âm thanh đầu tiên (thời gian mô hình + tra cứu)."""
        now = time.perf_counter()
        timing = self._timing
        if timing.text_sent_at is not None:
            origin, source, vad_end = timing.text_sent_at, "text", None
            timing.text_sent_at = None
        elif self._speech_end_at is not None:
            origin, source, vad_end = self._speech_end_at, "voice", self._vad_end_at
        else:
            return
        self._speech_end_at = None
        self._vad_end_at = None
        log_event(
            "first_audio",
            session_id=self._session_id,
            source=source,
            latency_ms=round((now - origin) * 1000, 1),
            after_vad_ms=round((now - vad_end) * 1000, 1) if vad_end is not None else None,
        )

    async def _on_tool_call(self, call: ToolCall) -> None:
        if call.name in (SAVE_MEMORY_TOOL, FORGET_MEMORY_TOOL):
            payload = (
                await self._memory.run(call.name, call.args)
                if self._memory is not None
                else {"status": "error"}
            )
            await self._live.send_tool_response(call.call_id, call.name, payload)
            return
        await self._app.send_event(_state("searching"))
        if call.name != TOOL_NAME:
            payload = {"error": f"unknown tool: {call.name}"}
        else:
            query = str(call.args.get("query", "")).strip()
            result = await self._tools.run_tool(query)
            payload = result.payload
            log_event(
                "tool_call",
                session_id=self._session_id,
                query=query,
                hits=result.hits,
                latency_ms=result.latency_ms,
                error=result.error,
            )
        await self._live.send_tool_response(call.call_id, call.name, payload)
