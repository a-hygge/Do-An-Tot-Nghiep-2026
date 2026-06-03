"""Chạy MỘT câu hỏi bằng chữ qua một phiên Gemini Live thật; ghi lại bot làm gì
(có gọi kho, có dùng Google Search, nói gì, trễ bao lâu tới âm thanh đầu)."""
import asyncio
import time
from dataclasses import dataclass, field
from functools import lru_cache

from google.genai import types

from app.live import AudioOut, OutputTranscript, ToolCall, TurnComplete, WebSearch, translate
from app.prompts import FORGET_MEMORY_TOOL, SAVE_MEMORY_TOOL, TOOL_NAME
from app.retriever import ToolRunner
from eval.common import gemini_client

LIVE_MODEL = "gemini-3.8-live"  # = Settings.gemini_live_model
TURN_TIMEOUT_S = 60.0


@dataclass
class TurnResult:
    answer: str = ""
    kb_calls: int = 0  # số lần gọi search_culture_kb
    kb_hits_first: int | None = None  # số kết quả (qua ngưỡng) của lần gọi kho đầu tiên
    web: bool = False  # có tín hiệu Google Search (grounding_metadata)
    web_queries: list[str] = field(default_factory=list)
    first_audio_ms: float | None = None
    error: str | None = None

    @property
    def kb(self) -> bool:
        return self.kb_calls > 0


@lru_cache(maxsize=1)
def _client():
    return gemini_client()


async def _answer_tool(call: ToolCall, session, result: TurnResult, tools: ToolRunner | None) -> None:
    if call.name == TOOL_NAME and tools is not None:
        run = await tools.run_tool(str(call.args.get("query", "")).strip())
        result.kb_calls += 1
        if result.kb_hits_first is None:
            result.kb_hits_first = len(run.hits)
        payload = run.payload
    elif call.name == SAVE_MEMORY_TOOL:
        payload = {"status": "saved", "id": 0}
    elif call.name == FORGET_MEMORY_TOOL:
        payload = {"status": "forgotten"}
    else:
        payload = {"error": f"unknown tool: {call.name}"}
    await session.send_tool_response(
        function_responses=[types.FunctionResponse(id=call.call_id, name=call.name, response=payload)]
    )


async def _handle(event, session, result: TurnResult, parts: list[str], started: float, tools) -> bool:
    """Trả True khi hết lượt."""
    if isinstance(event, AudioOut):
        if result.first_audio_ms is None:
            result.first_audio_ms = round((time.perf_counter() - started) * 1000, 1)
    elif isinstance(event, OutputTranscript):
        if event.text:
            parts.append(event.text)
    elif isinstance(event, WebSearch):
        result.web = True
        result.web_queries += [q for q in event.queries if q not in result.web_queries]
    elif isinstance(event, ToolCall):
        await _answer_tool(event, session, result, tools)
    elif isinstance(event, TurnComplete):
        return True
    return False


async def ask(config: types.LiveConnectConfig, question: str, tools: ToolRunner | None) -> TurnResult:
    result = TurnResult()
    parts: list[str] = []
    try:
        async with asyncio.timeout(TURN_TIMEOUT_S):
            async with _client().aio.live.connect(model=LIVE_MODEL, config=config) as session:
                started = time.perf_counter()
                await session.send_realtime_input(text=question)
                done = False
                while not done:
                    got_any = False
                    async for message in session.receive():
                        got_any = True
                        for event in translate(message):
                            done = await _handle(event, session, result, parts, started, tools) or done
                        if done:
                            break
                    if not got_any:
                        break
    except Exception as exc:  # noqa: BLE001 - ghi lại lỗi, không làm hỏng cả đợt đo
        result.error = f"{type(exc).__name__}: {exc}"[:300]
    result.answer = "".join(parts).strip()
    return result


async def ask_with_retry(config, question: str, tools: ToolRunner | None, attempts: int = 2) -> TurnResult:
    result = TurnResult()
    for _ in range(attempts):
        result = await ask(config, question, tools)
        if result.error is None or result.answer:
            return result
        await asyncio.sleep(2)
    return result
