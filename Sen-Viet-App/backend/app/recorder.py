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
