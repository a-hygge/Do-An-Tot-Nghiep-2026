import re

from app.dataset import QA

VOCAB = ["hà", "nội", "thủ", "đô", "tết", "bánh", "chưng", "trần", "hưng", "đạo", "tòa", "án", "luật"]
DIM = len(VOCAB) + 1

SAMPLE = [
    QA(1, "Thủ đô của Việt Nam là gì?", "Hà Nội là thủ đô.", "Culture", "Xã hội", "train"),
    QA(2, "Bánh chưng gắn với dịp nào?", "Bánh chưng gắn với Tết.", "Culture", "Phong tục tập quán", "train"),
    QA(3, "Ai chỉ huy quân dân nhà Trần chống Nguyên?", "Trần Hưng Đạo.", "History", None, "test"),
]


def bow_vector(text: str) -> list[float]:
    """Vector bag-of-words theo VOCAB; thành phần cuối 0.01 để không bao giờ là vector 0."""
    words = re.findall(r"\w+", text.lower())
    return [float(words.count(w)) for w in VOCAB] + [0.01]


class FakeEmbedder:
    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    async def embed(self, texts: list[str]) -> list[list[float]]:
        self.calls.append(list(texts))
        return [bow_vector(t) for t in texts]


import asyncio  # noqa: E402

from app.retriever import ToolResult  # noqa: E402


class FakeLive:
    """Phát lần lượt các LiveEvent trong script, rồi (tuỳ chọn) treo như kết nối mở hoặc ném lỗi."""

    def __init__(self, script=(), hold_open: bool = False, error: Exception | None = None) -> None:
        self.script = list(script)
        self.hold_open = hold_open
        self.error = error
        self.sent_audio: list[bytes] = []
        self.sent_text: list[str] = []
        self.tool_responses: list[tuple[str, str, dict]] = []

    async def send_audio(self, pcm16k: bytes) -> None:
        self.sent_audio.append(pcm16k)

    async def send_text(self, text: str) -> None:
        self.sent_text.append(text)

    async def send_tool_response(self, call_id: str, name: str, payload: dict) -> None:
        self.tool_responses.append((call_id, name, payload))

    async def events(self):
        for event in self.script:
            yield event
        if self.error:
            raise self.error
        if self.hold_open:
            await asyncio.Event().wait()


class FakeApp:
    """Phía app: `incoming` là những gì app gửi lên (bytes, dict, hoặc None = ngắt kết nối)."""

    def __init__(self, incoming=()) -> None:
        self.incoming: asyncio.Queue = asyncio.Queue()
        for item in incoming:
            self.incoming.put_nowait(item)
        self.audio: list[bytes] = []
        self.events: list[dict] = []

    async def receive(self):
        return await self.incoming.get()

    async def send_audio(self, data: bytes) -> None:
        self.audio.append(data)

    async def send_event(self, event: dict) -> None:
        self.events.append(event)


class FakeTools:
    def __init__(self, result: ToolResult | None = None) -> None:
        self.result = result or ToolResult({"results": [{"question": "q", "answer": "a", "category": "Culture"}]}, [(1, 0.9)], 12.0)
        self.queries: list[str] = []

    async def run_tool(self, query: str) -> ToolResult:
        self.queries.append(query)
        return self.result


from app.auth.google import GoogleIdentity  # noqa: E402
from app.auth.mailer import MailError  # noqa: E402


class FakeMailer:
    def __init__(self) -> None:
        self.sent: list[dict] = []
        self.fail = False

    async def send_otp(self, to_email: str, display_name: str, code: str, purpose: str) -> None:
        if self.fail:
            raise MailError("boom")
        self.sent.append({"to": to_email, "name": display_name, "code": code, "purpose": purpose})

    @property
    def last_code(self) -> str:
        return self.sent[-1]["code"]


class FakeGoogle:
    def __init__(self, identity: GoogleIdentity | None = None, error: Exception | None = None) -> None:
        self.identity = identity
        self.error = error

    async def verify(self, token: str) -> GoogleIdentity:
        if self.error:
            raise self.error
        assert self.identity is not None
        return self.identity


import uuid  # noqa: E402


class FakeConversationStore:
    """ConversationStore trong bộ nhớ, có thể giả lập DB hỏng / treo."""

    def __init__(
        self,
        *,
        fail_open: bool = False,
        hang_open: bool = False,
        fail_append_times: int = 0,
        fail_close: bool = False,
    ) -> None:
        self.conversation_id = uuid.uuid4()
        self.fail_open = fail_open
        self.hang_open = hang_open
        self.fail_append_times = fail_append_times
        self.fail_close = fail_close
        self.opened_for: list[uuid.UUID] = []
        self.messages: list[tuple[str, str]] = []
        self.closed: list[tuple[uuid.UUID, str]] = []

    async def open_conversation(self, user_id):
        if self.hang_open:
            await asyncio.Event().wait()
        if self.fail_open:
            raise OSError("db down")
        self.opened_for.append(user_id)
        return self.conversation_id

    async def append_message(self, conversation_id, role, text):
        if self.fail_append_times > 0:
            self.fail_append_times -= 1
            raise OSError("db down")
        self.messages.append((role, text))

    async def close_conversation(self, conversation_id, reason):
        if self.fail_close:
            raise OSError("db down")
        self.closed.append((conversation_id, reason))

