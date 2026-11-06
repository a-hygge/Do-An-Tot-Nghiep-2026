# Plan 9: Nhân vật và màn Nói chuyện mới Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. Trong dự án này việc code được giao cho `agy` (xem ghi chú "Cách thực thi" bên dưới).

**Goal:** Thay màn Nói chuyện bằng màn có cô Hương đứng giữa ao sen phủ gần hết màn hình, đổi dáng theo trạng thái, chuyển động nhẹ, hàng chip gợi ý chạm là hỏi, và thẻ lời thoại kính mờ.

**Architecture:** Backend thêm tin nhắn WebSocket `{"type":"text"}` để chip gợi ý hỏi bằng chữ (vẫn vào Lịch sử). Android thêm `MascotState` (suy ra từ `Phase` cộng hai cờ ngắn hạn "chào" và "vui mừng"), `AvatarStage` (nền ao sen + dáng đổi mờ chéo + thở/đung đưa/nhún), `SuggestionChips`, `TranscriptCard`, và viết lại `VoiceContent`. Hàm tính cỡ nhân vật và suy ra trạng thái là hàm thuần để test JVM.

**Tech Stack:** Python FastAPI + google-genai (backend); Kotlin, Jetpack Compose (animation-core), JUnit + kotlinx-coroutines-test (Android). Không thêm thư viện mới.

**Phạm vi:** theo `docs/superpowers/specs/2026-12-02-ui-redesign-design.md` mục 5–6, **trừ** chớp mắt và miệng theo âm lượng (spec mục 5, chuyển động "mức B"). Hai phần đó cần đo toạ độ mắt/miệng từng dáng và đường lấy âm lượng phát, nên tách sang **Plan 10** sau khi người dùng xem bản chạy của plan này. Plan này đạt "mức A": thở, đung đưa, nhún khi đổi dáng, mờ chéo giữa dáng.

**Đã làm sẵn (Claude, commit 4a2c15c):** tài nguyên `android/app/src/main/res/drawable-nodpi/pond_background.webp` (768×1376, 63 KB, nền ao sen trống ở giữa). Sáu ảnh dáng `mascot_{listen,think,speak,greet,happy,sorry}.webp` (675×1097, nền trong suốt) đã có từ plan 8.

**Cách thực thi:** giao `agy -p "<prompt>" --model gemini-4-neon-high --dangerously-skip-permissions` chạy nền, 3 lượt: **Lượt A** = Task 1; **Lượt B** = Task 2 và 3; **Lượt C** = Task 4, 5, 6. Mỗi task một commit, dừng và báo cáo nếu kết quả bất ngờ, không đụng `docs/`, không in hay commit bí mật. Task 7 do Claude làm (build, deploy, cài máy, kiểm thử tay cùng người dùng).

---

## Cấu trúc tệp

| Tệp | Việc |
|---|---|
| `backend/app/live.py` (sửa) | `LiveSession.send_text`, `GeminiLiveSession.send_text` |
| `backend/app/voice_bridge.py` (sửa) | nhận `{"type":"text"}`, chuẩn hoá, gửi Gemini, phát `InputTranscript` cho recorder và app |
| `backend/tests/fakes.py`, `test_live.py`, `test_voice_bridge.py` (sửa) | test cho phần trên |
| `android/.../protocol/Protocol.kt` (sửa) | `Protocol.textMessage(text)` |
| `android/.../voice/VoiceConnection.kt`, `OkHttpVoiceConnector.kt` (sửa) | `sendText` |
| `android/.../ui/MascotState.kt` (mới) | `MascotState`, `mascotStateFor`, `isThanks`, `toPose` |
| `android/.../ui/VoiceViewModel.kt` (sửa) | cờ `greeting`/`happy`, `UiState.mascot`, `ask(text)` |
| `android/.../ui/components/AvatarLayout.kt` (mới) | tính cỡ nhân vật (thuần) |
| `android/.../ui/components/AvatarStage.kt` (mới) | nền ao sen + dáng + chuyển động |
| `android/.../ui/components/SuggestionChips.kt` (mới) | danh sách câu gợi ý + hàng chip |
| `android/.../ui/components/TranscriptCard.kt` (mới) | `latestExchange` (thuần) + thẻ kính mờ |
| `android/.../ui/VoiceScreen.kt` (sửa) | màn Nói chuyện mới, giữ nguyên `MessageBubble` (màn Chi tiết lịch sử đang dùng) |

Đường dẫn Android đầy đủ: `android/app/src/main/java/com/example/vnculturevoicebot/...`; test: `android/app/src/test/java/com/example/vnculturevoicebot/...`.

---

### Task 1: Backend nhận tin nhắn văn bản

**Files:**
- Modify: `backend/app/live.py` (giao diện `LiveSession` và `GeminiLiveSession`)
- Modify: `backend/app/voice_bridge.py` (`run_bridge`, `_uplink`)
- Modify: `backend/tests/fakes.py` (`FakeLive`)
- Test: `backend/tests/test_live.py`, `backend/tests/test_voice_bridge.py`

- [ ] **Step 1: Viết test thất bại cho bộ chuyển Gemini**

Thêm vào cuối `backend/tests/test_live.py`:

```python
async def test_session_send_text():
    sdk = FakeSdkSession(turns=[])
    session = GeminiLiveSession(sdk)

    await session.send_text("Tết Nguyên Đán có ý nghĩa gì?")

    assert sdk.realtime == [{"text": "Tết Nguyên Đán có ý nghĩa gì?"}]
```

- [ ] **Step 2: Chạy test, phải thất bại**

Run (từ thư mục `backend`): `PYTHONUTF8=1 .venv/Scripts/python -m pytest tests/test_live.py::test_session_send_text -q`
Expected: FAIL với `AttributeError: 'GeminiLiveSession' object has no attribute 'send_text'`.

- [ ] **Step 3: Cài đặt `send_text`**

Trong `backend/app/live.py`, ở `class LiveSession(Protocol)` thêm ngay sau dòng `send_audio`:

```python
    async def send_text(self, text: str) -> None: ...
```

Trong `class GeminiLiveSession`, thêm ngay sau phương thức `send_audio`:

```python
    async def send_text(self, text: str) -> None:
        await self._session.send_realtime_input(text=text)
```

- [ ] **Step 4: Chạy lại test, phải qua**

Run: `PYTHONUTF8=1 .venv/Scripts/python -m pytest tests/test_live.py::test_session_send_text -q`
Expected: `1 passed`.

- [ ] **Step 5: Viết test thất bại cho cầu nối**

Trong `backend/tests/fakes.py`, ở `class FakeLive.__init__` thêm dòng `self.sent_text: list[str] = []` ngay dưới `self.sent_audio: list[bytes] = []`, và thêm phương thức sau `send_audio`:

```python
    async def send_text(self, text: str) -> None:
        self.sent_text.append(text)
```

Thêm vào cuối `backend/tests/test_voice_bridge.py` (cần `InputTranscript`, đã import ở đầu tệp; `FakeRecorder` đã định nghĩa trong tệp này):

```python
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
```

- [ ] **Step 6: Chạy test, phải thất bại**

Run: `PYTHONUTF8=1 .venv/Scripts/python -m pytest tests/test_voice_bridge.py -q -k text_message`
Expected: 2 FAIL (`live.sent_text == []`).

- [ ] **Step 7: Cài đặt trong cầu nối**

Trong `backend/app/voice_bridge.py`, thêm hằng số và hàm ngay dưới hai dòng `MSG_...` ở đầu tệp:

```python
MAX_TEXT_CHARS = 500


def normalize_text(raw: object) -> str:
    """Câu hỏi gõ từ chip gợi ý: gộp khoảng trắng, cắt tối đa 500 ký tự; không phải chuỗi thì coi như rỗng."""
    if not isinstance(raw, str):
        return ""
    return " ".join(raw.split())[:MAX_TEXT_CHARS]
```

Trong `run_bridge`, đổi dòng tạo uplink thành:

```python
    uplink = asyncio.create_task(_uplink(app, live, recorder), name="uplink")
```

Đổi chữ ký hàm `_uplink` thành:

```python
async def _uplink(app: AppChannel, live: LiveSession, recorder: TranscriptSink | None = None) -> EndReason:
```

Trong thân `_uplink`, thay nhánh `elif message.get("type") == "stop": return EndReason.APP_STOP` bằng:

```python
            elif message.get("type") == "stop":
                return EndReason.APP_STOP
            elif message.get("type") == "text":
                text = normalize_text(message.get("text"))
                if text:
                    await live.send_text(text)
                    if recorder is not None:
                        recorder.record(InputTranscript(text, True))
                    await app.send_event({"type": "transcript", "role": "user", "text": text, "final": True})
```

(`InputTranscript` đã được import ở đầu `voice_bridge.py`.)

- [ ] **Step 8: Chạy toàn bộ test backend**

Run: `PYTHONUTF8=1 .venv/Scripts/python -m pytest -q`
Expected: tất cả xanh (Postgres test phải đang chạy ở cổng 5433: `docker compose -f docker-compose.dev.yml up -d postgres --wait` từ gốc repo). Hiện có 218 test, sau task này 221.

- [ ] **Step 9: Commit**

```bash
git add backend/app/live.py backend/app/voice_bridge.py backend/tests/fakes.py backend/tests/test_live.py backend/tests/test_voice_bridge.py
git commit -m "feat(backend): nhận tin nhắn văn bản để chip gợi ý hỏi được

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 2: Android gửi tin nhắn văn bản

**Files:**
- Modify: `android/app/src/main/java/com/example/vnculturevoicebot/protocol/Protocol.kt`
- Modify: `android/app/src/main/java/com/example/vnculturevoicebot/voice/VoiceConnection.kt`
- Modify: `android/app/src/main/java/com/example/vnculturevoicebot/voice/OkHttpVoiceConnector.kt`
- Modify: `android/app/src/test/java/com/example/vnculturevoicebot/ui/Fakes.kt`
- Test: `android/app/src/test/java/com/example/vnculturevoicebot/protocol/ProtocolTest.kt`

- [ ] **Step 1: Viết test thất bại**

Thêm vào `ProtocolTest.kt` các import `kotlinx.serialization.json.Json`, `kotlinx.serialization.json.jsonObject`, `kotlinx.serialization.json.jsonPrimitive` và test trong class:

```kotlin
    @Test
    fun textMessageEscapesQuotesAndNewlines() {
        val raw = Protocol.textMessage("Ông \"Táo\"\nlà ai?")
        val obj = Json.parseToJsonElement(raw).jsonObject
        assertEquals("text", obj["type"]!!.jsonPrimitive.content)
        assertEquals("Ông \"Táo\"\nlà ai?", obj["text"]!!.jsonPrimitive.content)
    }
```

- [ ] **Step 2: Chạy test, phải thất bại (không biên dịch được)**

Run (từ `android`): `./gradlew.bat testDebugUnitTest --tests "*ProtocolTest*"`
Expected: FAIL, `Unresolved reference: textMessage`.

- [ ] **Step 3: Cài đặt**

`Protocol.kt`: thêm import `kotlinx.serialization.json.buildJsonObject` và `kotlinx.serialization.json.put`, rồi trong `object Protocol` thêm sau `STOP_MESSAGE`:

```kotlin
    /** Tin nhắn hỏi bằng chữ (chip gợi ý): `{"type":"text","text":"..."}`. */
    fun textMessage(text: String): String = buildJsonObject {
        put("type", "text")
        put("text", text)
    }.toString()
```

`VoiceConnection.kt`: thêm vào interface `VoiceConnection` dưới `sendAudio`:

```kotlin
    fun sendText(text: String): Boolean
```

`OkHttpVoiceConnector.kt`: trong `object : VoiceConnection` thêm dưới `sendAudio`:

```kotlin
            override fun sendText(text: String): Boolean = socket.send(Protocol.textMessage(text))
```

`ui/Fakes.kt` (test): trong `FakeConnection` thêm `val sentTexts = mutableListOf<String>()` dưới `val sentAudio` và phương thức:

```kotlin
    override fun sendText(text: String): Boolean {
        sentTexts += text
        return true
    }
```

- [ ] **Step 4: Chạy toàn bộ test**

Run: `./gradlew.bat testDebugUnitTest`
Expected: BUILD SUCCESSFUL, 126 test pass (125 cũ + 1).

- [ ] **Step 5: Commit**

```bash
git add android/app/src
git commit -m "feat(android): gửi tin nhắn văn bản qua WebSocket

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 3: Trạng thái nhân vật và `ask` trong ViewModel

**Files:**
- Create: `android/app/src/main/java/com/example/vnculturevoicebot/ui/MascotState.kt`
- Modify: `android/app/src/main/java/com/example/vnculturevoicebot/ui/VoiceViewModel.kt`
- Test: `android/app/src/test/java/com/example/vnculturevoicebot/ui/MascotStateTest.kt` (mới)
- Test: `android/app/src/test/java/com/example/vnculturevoicebot/ui/VoiceViewModelMascotTest.kt` (mới)

- [ ] **Step 1: Viết test thuần thất bại**

Tạo `MascotStateTest.kt`:

```kotlin
package com.example.vnculturevoicebot.ui

import com.example.vnculturevoicebot.ui.components.MascotPose
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class MascotStateTest {
    @Test
    fun phaseMapsToPose() {
        assertEquals(MascotState.GREET, mascotStateFor(Phase.IDLE, greeting = false, happy = false))
        assertEquals(MascotState.GREET, mascotStateFor(Phase.CONNECTING, greeting = false, happy = false))
        assertEquals(MascotState.LISTEN, mascotStateFor(Phase.LISTENING, greeting = false, happy = false))
        assertEquals(MascotState.THINK, mascotStateFor(Phase.SEARCHING, greeting = false, happy = false))
        assertEquals(MascotState.SPEAK, mascotStateFor(Phase.SPEAKING, greeting = false, happy = false))
        assertEquals(MascotState.SORRY, mascotStateFor(Phase.ERROR, greeting = false, happy = false))
    }

    @Test
    fun greetingOnlyAffectsListening() {
        assertEquals(MascotState.GREET, mascotStateFor(Phase.LISTENING, greeting = true, happy = false))
        assertEquals(MascotState.SPEAK, mascotStateFor(Phase.SPEAKING, greeting = true, happy = false))
    }

    @Test
    fun happyOverridesEverythingExceptError() {
        assertEquals(MascotState.HAPPY, mascotStateFor(Phase.SPEAKING, greeting = false, happy = true))
        assertEquals(MascotState.HAPPY, mascotStateFor(Phase.LISTENING, greeting = true, happy = true))
        assertEquals(MascotState.SORRY, mascotStateFor(Phase.ERROR, greeting = false, happy = true))
    }

    @Test
    fun everyStateHasAPose() {
        MascotState.entries.forEach { assertEquals(it.name, it.toPose().name) }
        assertEquals(MascotState.entries.size, MascotPose.entries.size)
    }

    @Test
    fun detectsThanksAndPraise() {
        assertTrue(isThanks("Cảm ơn cô nhé"))
        assertTrue(isThanks("CÁM ƠN"))
        assertTrue(isThanks("Ok, thank you nhé"))
        assertTrue(isThanks("Hay quá!"))
        assertFalse(isThanks("Tết Nguyên Đán là gì?"))
        assertFalse(isThanks(""))
    }
}
```

- [ ] **Step 2: Chạy, phải thất bại**

Run: `./gradlew.bat testDebugUnitTest --tests "*MascotStateTest*"`
Expected: FAIL `Unresolved reference: MascotState`.

- [ ] **Step 3: Tạo `MascotState.kt`**

```kotlin
package com.example.vnculturevoicebot.ui

import com.example.vnculturevoicebot.ui.components.MascotPose
import java.text.Normalizer

/** Dáng của cô Hương trên màn Nói chuyện. Tên trùng với [MascotPose]. */
enum class MascotState { LISTEN, THINK, SPEAK, GREET, HAPPY, SORRY }

fun MascotState.toPose(): MascotPose = MascotPose.valueOf(name)

/**
 * Suy ra dáng từ trạng thái phiên.
 * - lỗi luôn là Ngại ngùng;
 * - `happy` (vừa được cảm ơn/khen) thắng mọi trạng thái còn lại;
 * - `greeting` (mới vào phiên) chỉ đổi dáng Lắng nghe thành Chào;
 * - chờ và đang nối cũng là Chào để mời người dùng nói.
 */
fun mascotStateFor(phase: Phase, greeting: Boolean, happy: Boolean): MascotState = when {
    phase == Phase.ERROR -> MascotState.SORRY
    happy -> MascotState.HAPPY
    phase == Phase.SEARCHING -> MascotState.THINK
    phase == Phase.SPEAKING -> MascotState.SPEAK
    phase == Phase.LISTENING -> if (greeting) MascotState.GREET else MascotState.LISTEN
    else -> MascotState.GREET
}

private val THANKS_KEYWORDS = listOf("cảm ơn", "cám ơn", "thank", "giỏi quá", "hay quá", "tuyệt vời", "tuyệt quá")

/** Lời người dùng có chứa từ cảm ơn hoặc khen (so khớp từ khoá đơn giản, không phân biệt hoa thường). */
fun isThanks(text: String): Boolean {
    val normalized = Normalizer.normalize(text, Normalizer.Form.NFC).lowercase()
    return THANKS_KEYWORDS.any { normalized.contains(it) }
}
```

- [ ] **Step 4: Chạy lại test thuần, phải qua**

Run: `./gradlew.bat testDebugUnitTest --tests "*MascotStateTest*"`
Expected: PASS (5 test).

- [ ] **Step 5: Viết test ViewModel thất bại**

Tạo `VoiceViewModelMascotTest.kt`:

```kotlin
package com.example.vnculturevoicebot.ui

import com.example.vnculturevoicebot.protocol.Role
import com.example.vnculturevoicebot.protocol.ServerEvent
import com.example.vnculturevoicebot.voice.SocketEvent
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.advanceTimeBy
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class VoiceViewModelMascotTest {
    private val dispatcher = UnconfinedTestDispatcher()

    @get:Rule
    val mainRule = MainDispatcherRule(dispatcher)

    private val connector = FakeConnector()
    private val audio = FakeAudio()
    private val tokens = FakeTokens()
    private val vm = VoiceViewModel(connector, audio, tokens)

    private fun server(event: ServerEvent) = connector.last.emit(SocketEvent.Server(event))

    private fun startAndOpen() {
        vm.start()
        connector.last.emit(SocketEvent.Opened)
        server(ServerEvent.State("listening"))
    }

    @Test
    fun firstListeningShowsGreetingForTwoSecondsOnly() {
        startAndOpen()
        assertEquals(MascotState.GREET, vm.state.value.mascot)

        dispatcher.scheduler.advanceTimeBy(2_001)
        assertEquals(MascotState.LISTEN, vm.state.value.mascot)

        server(ServerEvent.State("speaking"))
        server(ServerEvent.State("listening"))
        assertEquals(MascotState.LISTEN, vm.state.value.mascot)
    }

    @Test
    fun thanksShowHappyForTwoSeconds() {
        startAndOpen()
        dispatcher.scheduler.advanceTimeBy(2_001)

        server(ServerEvent.Transcript(Role.USER, "Cảm ơn cô nhé", true))
        assertTrue(vm.state.value.happy)
        assertEquals(MascotState.HAPPY, vm.state.value.mascot)

        dispatcher.scheduler.advanceTimeBy(2_001)
        assertFalse(vm.state.value.happy)
        assertEquals(MascotState.LISTEN, vm.state.value.mascot)
    }

    @Test
    fun botThanksDoNotTriggerHappy() {
        startAndOpen()
        server(ServerEvent.Transcript(Role.BOT, "Cảm ơn bạn đã hỏi", false))
        assertFalse(vm.state.value.happy)
    }

    @Test
    fun stopClearsGreetingAndHappy() {
        startAndOpen()
        server(ServerEvent.Transcript(Role.USER, "cảm ơn", true))
        vm.stop()
        assertFalse(vm.state.value.greeting)
        assertFalse(vm.state.value.happy)
        assertEquals(MascotState.GREET, vm.state.value.mascot)
    }

    @Test
    fun askWhileListeningSendsText() {
        startAndOpen()
        vm.ask("  Tết là gì?  ")
        assertEquals(listOf("Tết là gì?"), connector.last.sentTexts)
    }

    @Test
    fun askWhileSpeakingFlushesPlaybackThenSends() {
        startAndOpen()
        server(ServerEvent.State("speaking"))
        vm.ask("Áo dài có từ khi nào?")
        assertEquals(1, audio.flushes)
        assertEquals(listOf("Áo dài có từ khi nào?"), connector.last.sentTexts)
    }

    @Test
    fun askWhenIdleStartsSessionAndSendsAfterListening() {
        vm.ask("Trần Hưng Đạo là ai?")
        assertEquals(Phase.CONNECTING, vm.state.value.phase)
        assertTrue(connector.last.sentTexts.isEmpty())

        connector.last.emit(SocketEvent.Opened)
        assertTrue(connector.last.sentTexts.isEmpty())

        server(ServerEvent.State("listening"))
        assertEquals(listOf("Trần Hưng Đạo là ai?"), connector.last.sentTexts)

        server(ServerEvent.State("speaking"))
        server(ServerEvent.State("listening"))
        assertEquals(1, connector.last.sentTexts.size)
    }

    @Test
    fun blankAskIsIgnored() {
        vm.ask("   ")
        assertEquals(Phase.IDLE, vm.state.value.phase)
        assertTrue(connector.connections.isEmpty())
    }

    @Test
    fun stopDropsPendingAsk() {
        vm.ask("Câu hỏi chờ")
        vm.stop()
        vm.start()
        connector.last.emit(SocketEvent.Opened)
        server(ServerEvent.State("listening"))
        assertTrue(connector.last.sentTexts.isEmpty())
    }
}
```

- [ ] **Step 6: Chạy, phải thất bại**

Run: `./gradlew.bat testDebugUnitTest --tests "*VoiceViewModelMascotTest*"`
Expected: FAIL `Unresolved reference: mascot` / `ask`.

- [ ] **Step 7: Cài đặt trong `VoiceViewModel.kt`**

(a) Thêm import: `kotlinx.coroutines.delay`.

(b) Thay `data class UiState` bằng:

```kotlin
data class UiState(
    val phase: Phase = Phase.IDLE,
    val messages: List<ChatMessage> = emptyList(),
    val error: String? = null,
    /** Vài giây đầu của phiên: cô chào. */
    val greeting: Boolean = false,
    /** Vài giây sau khi người dùng cảm ơn hoặc khen: cô vui mừng. */
    val happy: Boolean = false,
) {
    val sessionActive: Boolean
        get() = phase == Phase.CONNECTING || phase == Phase.LISTENING ||
            phase == Phase.SEARCHING || phase == Phase.SPEAKING

    val mascot: MascotState
        get() = mascotStateFor(phase, greeting, happy)
}
```

(c) Trong class thêm các trường dưới `private var authRetried = false`:

```kotlin
    private var greetingJob: Job? = null
    private var happyJob: Job? = null
    private var greetedThisSession = false
    private var pendingAsk: String? = null
```

(d) Trong `start()` đặt `greetedThisSession = false` ngay sau `authRetried = false`.

(e) Thay `stop()` bằng:

```kotlin
    fun stop() {
        connection?.sendStop()
        teardown()
        _state.update {
            it.copy(phase = Phase.IDLE, messages = finalized(it.messages), greeting = false, happy = false)
        }
    }
```

(f) Thêm hàm `ask` ngay sau `clear()`:

```kotlin
    /**
     * Hỏi bằng chữ (chip gợi ý). Đang trong phiên: gửi ngay (nếu cô đang nói thì dừng tiếng cũ trước).
     * Chưa có phiên: mở phiên và gửi khi server báo "listening" lần đầu.
     */
    fun ask(text: String) {
        val question = text.trim()
        if (question.isEmpty()) return
        val conn = connection
        val phase = _state.value.phase
        if (conn != null && (phase == Phase.LISTENING || phase == Phase.SEARCHING || phase == Phase.SPEAKING)) {
            if (phase == Phase.SPEAKING) audio.flushPlayback()
            conn.sendText(question)
            return
        }
        pendingAsk = question
        if (!_state.value.sessionActive) start()
    }
```

(g) Trong `onServerEvent`, thay nhánh `"listening" -> ...` bằng:

```kotlin
                "listening" -> {
                    _state.update { it.copy(phase = Phase.LISTENING, messages = finalized(it.messages)) }
                    if (!greetedThisSession) {
                        greetedThisSession = true
                        showGreeting()
                    }
                    pendingAsk?.let { question ->
                        pendingAsk = null
                        connection?.sendText(question)
                    }
                }
```

(h) Trong `addTranscript` thêm dòng đầu hàm:

```kotlin
        if (event.role == Role.USER && isThanks(event.text)) showHappy()
```

(i) Thêm hai hàm riêng tư ngay trên `private fun fail`:

```kotlin
    private fun showGreeting() {
        greetingJob?.cancel()
        _state.update { it.copy(greeting = true) }
        greetingJob = viewModelScope.launch {
            delay(MASCOT_MOMENT_MS)
            _state.update { it.copy(greeting = false) }
        }
    }

    private fun showHappy() {
        happyJob?.cancel()
        _state.update { it.copy(happy = true) }
        happyJob = viewModelScope.launch {
            delay(MASCOT_MOMENT_MS)
            _state.update { it.copy(happy = false) }
        }
    }
```

(j) Trong `fail` đổi dòng cập nhật trạng thái thành:

```kotlin
        _state.update {
            it.copy(
                phase = Phase.ERROR,
                error = message,
                messages = finalized(it.messages),
                greeting = false,
                happy = false,
            )
        }
```

(k) Trong `teardown()` thêm đầu hàm:

```kotlin
        greetingJob?.cancel()
        greetingJob = null
        happyJob?.cancel()
        happyJob = null
        pendingAsk = null
```

(l) Trong `companion object` thêm `const val MASCOT_MOMENT_MS = 2_000L`.

Lưu ý: `dropConnection()` (dùng khi nối lại sau 4401) KHÔNG đụng tới `pendingAsk` và hai job, nên câu hỏi chờ vẫn được gửi sau khi nối lại.

- [ ] **Step 8: Chạy toàn bộ test**

Run: `./gradlew.bat testDebugUnitTest`
Expected: BUILD SUCCESSFUL, 140 test pass (126 + 5 `MascotStateTest` + 9 `VoiceViewModelMascotTest`). Các test cũ trong `VoiceViewModelTest` phải vẫn xanh.

- [ ] **Step 9: Commit**

```bash
git add android/app/src
git commit -m "feat(android): trạng thái nhân vật, cờ chào và vui mừng, hỏi bằng chữ

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 4: Sân khấu nhân vật (`AvatarLayout`, `AvatarStage`)

**Files:**
- Create: `android/app/src/main/java/com/example/vnculturevoicebot/ui/components/AvatarLayout.kt`
- Create: `android/app/src/main/java/com/example/vnculturevoicebot/ui/components/AvatarStage.kt`
- Test: `android/app/src/test/java/com/example/vnculturevoicebot/ui/components/AvatarLayoutTest.kt`

- [ ] **Step 1: Viết test thất bại**

```kotlin
package com.example.vnculturevoicebot.ui.components

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class AvatarLayoutTest {
    @Test
    fun tallAreaIsLimitedByWidth() {
        val size = AvatarLayout.size(availableWidth = 400f, availableHeight = 1000f)
        assertEquals(312f, size.width, 0.01f)
        assertEquals(312f / AvatarLayout.POSE_ASPECT, size.height, 0.01f)
    }

    @Test
    fun shortAreaIsLimitedByHeightSoTheHatStaysInFrame() {
        val size = AvatarLayout.size(availableWidth = 400f, availableHeight = 400f)
        assertEquals(400f, size.height, 0.01f)
        assertEquals(400f * AvatarLayout.POSE_ASPECT, size.width, 0.01f)
    }

    @Test
    fun neverExceedsTheAvailableSpaceAndKeepsAspect() {
        listOf(300f to 300f, 360f to 520f, 411f to 640f, 600f to 900f, 200f to 2000f).forEach { (w, h) ->
            val size = AvatarLayout.size(w, h)
            assertTrue(size.width <= w * AvatarLayout.TARGET_WIDTH_FRACTION + 0.01f)
            assertTrue(size.height <= h + 0.01f)
            assertEquals(AvatarLayout.POSE_ASPECT, size.width / size.height, 0.001f)
        }
    }
}
```

- [ ] **Step 2: Chạy, phải thất bại**

Run: `./gradlew.bat testDebugUnitTest --tests "*AvatarLayoutTest*"`
Expected: FAIL `Unresolved reference: AvatarLayout`.

- [ ] **Step 3: Tạo `AvatarLayout.kt`**

```kotlin
package com.example.vnculturevoicebot.ui.components

data class AvatarSize(val width: Float, val height: Float)

/** Tính cỡ nhân vật trên sân khấu. Hàm thuần để test, đơn vị tuỳ ý (px hoặc dp). */
object AvatarLayout {
    /** Rộng / cao của mọi ảnh dáng (675 x 1097). */
    const val POSE_ASPECT = 675f / 1097f

    /** Người dùng chọn "to hơn một chút": nhân vật chiếm 78% chiều rộng. */
    const val TARGET_WIDTH_FRACTION = 0.78f

    /**
     * Ưu tiên 78% chiều rộng; nếu cao quá vùng cho phép thì co theo chiều cao
     * để nón lá luôn nằm trọn khung.
     */
    fun size(availableWidth: Float, availableHeight: Float): AvatarSize {
        val byWidth = availableWidth * TARGET_WIDTH_FRACTION
        val heightFromWidth = byWidth / POSE_ASPECT
        return if (heightFromWidth <= availableHeight) {
            AvatarSize(byWidth, heightFromWidth)
        } else {
            AvatarSize(availableHeight * POSE_ASPECT, availableHeight)
        }
    }
}
```

- [ ] **Step 4: Chạy lại test, phải qua**

Run: `./gradlew.bat testDebugUnitTest --tests "*AvatarLayoutTest*"`
Expected: PASS (3 test).

- [ ] **Step 5: Tạo `AvatarStage.kt`**

```kotlin
package com.example.vnculturevoicebot.ui.components

import androidx.compose.animation.Crossfade
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.TransformOrigin
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.example.vnculturevoicebot.R

/**
 * Sân khấu: nền ao sen phủ kín, cô Hương đứng giữa, neo phía dưới.
 *
 * @param topInset khoảng chừa phía trên (dưới thanh trạng thái) cho pill trạng thái.
 * @param bottomInset khoảng từ đáy sân khấu tới chân nhân vật; phần thân dưới có thể nằm sau các điều khiển kính mờ.
 */
@Composable
fun AvatarStage(
    pose: MascotPose,
    modifier: Modifier = Modifier,
    topInset: Dp = 0.dp,
    bottomInset: Dp = 0.dp,
) {
    Box(modifier = modifier.fillMaxSize()) {
        Image(
            painter = painterResource(R.drawable.pond_background),
            contentDescription = null,
            modifier = Modifier.fillMaxSize(),
            contentScale = ContentScale.Crop,
        )
        BoxWithConstraints(
            modifier = Modifier
                .fillMaxSize()
                .statusBarsPadding()
                .padding(top = topInset, bottom = bottomInset),
        ) {
            val density = LocalDensity.current
            val avatar = AvatarLayout.size(
                availableWidth = with(density) { maxWidth.toPx() },
                availableHeight = with(density) { maxHeight.toPx() },
            )
            MascotMotion(
                pose = pose,
                modifier = Modifier
                    .align(Alignment.BottomCenter)
                    .size(
                        width = with(density) { avatar.width.toDp() },
                        height = with(density) { avatar.height.toDp() },
                    ),
            )
        }
    }
}

/**
 * Chuyển động mức A: thở nhẹ, đung đưa rất nhỏ, nhún khi đổi dáng, mờ chéo giữa các dáng.
 * Mọi biến đổi lấy gốc ở chân nhân vật để người không bị trượt khỏi mặt nước.
 */
@Composable
private fun MascotMotion(pose: MascotPose, modifier: Modifier = Modifier) {
    val idle = rememberInfiniteTransition(label = "mascot-idle")
    val breath by idle.animateFloat(
        initialValue = 0f,
        targetValue = 1f,
        animationSpec = infiniteRepeatable(tween(3_200, easing = FastOutSlowInEasing), RepeatMode.Reverse),
        label = "breath",
    )
    val sway by idle.animateFloat(
        initialValue = -1f,
        targetValue = 1f,
        animationSpec = infiniteRepeatable(tween(4_600, easing = FastOutSlowInEasing), RepeatMode.Reverse),
        label = "sway",
    )
    val bounce = remember { Animatable(0f) }
    LaunchedEffect(pose) {
        bounce.snapTo(1f)
        bounce.animateTo(0f, spring(dampingRatio = 0.45f, stiffness = Spring.StiffnessLow))
    }

    Box(
        modifier = modifier.graphicsLayer {
            transformOrigin = TransformOrigin(0.5f, 1f)
            scaleY = 1f + 0.012f * breath - 0.03f * bounce.value
            scaleX = 1f - 0.004f * breath + 0.015f * bounce.value
            rotationZ = 0.9f * sway
        },
    ) {
        Crossfade(targetState = pose, animationSpec = tween(220), label = "mascot-pose") { current ->
            Image(
                painter = painterResource(current.res),
                contentDescription = stringResource(R.string.character_name),
                modifier = Modifier.fillMaxSize(),
                contentScale = ContentScale.Fit,
                alignment = Alignment.BottomCenter,
            )
        }
    }
}
```

- [ ] **Step 6: Biên dịch**

Run: `./gradlew.bat assembleDebug`
Expected: BUILD SUCCESSFUL (chưa dùng ở đâu nên chưa thấy trên máy).

- [ ] **Step 7: Commit**

```bash
git add android/app/src
git commit -m "feat(android): sân khấu nhân vật với nền ao sen và chuyển động thở, đung đưa, nhún

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 5: Hàng chip gợi ý và thẻ lời thoại

**Files:**
- Create: `android/app/src/main/java/com/example/vnculturevoicebot/ui/components/SuggestionChips.kt`
- Create: `android/app/src/main/java/com/example/vnculturevoicebot/ui/components/TranscriptCard.kt`
- Test: `android/app/src/test/java/com/example/vnculturevoicebot/ui/components/SuggestionsTest.kt`
- Test: `android/app/src/test/java/com/example/vnculturevoicebot/ui/components/TranscriptCardTest.kt`

- [ ] **Step 1: Viết test thất bại cho chip**

```kotlin
package com.example.vnculturevoicebot.ui.components

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class SuggestionsTest {
    @Test
    fun suggestionsAreShortUniqueQuestions() {
        assertTrue(VoiceSuggestions.size in 4..6)
        assertEquals(VoiceSuggestions.size, VoiceSuggestions.toSet().size)
        VoiceSuggestions.forEach {
            assertTrue(it.endsWith("?"))
            assertTrue(it.length <= 45)
        }
    }
}
```

- [ ] **Step 2: Viết test thất bại cho thẻ lời thoại**

```kotlin
package com.example.vnculturevoicebot.ui.components

import com.example.vnculturevoicebot.protocol.Role
import com.example.vnculturevoicebot.ui.ChatMessage
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class TranscriptCardTest {
    private fun msg(id: Long, role: Role, text: String) = ChatMessage(id, role, text, final = true)

    @Test
    fun emptyConversationHasNothingToShow() {
        assertEquals(Exchange(null, null), latestExchange(emptyList()))
    }

    @Test
    fun showsLastQuestionAndItsAnswer() {
        val messages = listOf(
            msg(0, Role.USER, "Câu cũ"),
            msg(1, Role.BOT, "Trả lời cũ"),
            msg(2, Role.USER, " Tết là gì? "),
            msg(3, Role.BOT, " Tết là dịp lễ lớn. "),
        )
        assertEquals(Exchange("Tết là gì?", "Tết là dịp lễ lớn."), latestExchange(messages))
    }

    @Test
    fun whileTheUserIsSpeakingOnlyTheirTextShows() {
        val messages = listOf(
            msg(0, Role.USER, "Câu cũ"),
            msg(1, Role.BOT, "Trả lời cũ"),
            msg(2, Role.USER, "Câu mới đang nói"),
        )
        val exchange = latestExchange(messages)
        assertEquals("Câu mới đang nói", exchange.user)
        assertNull(exchange.bot)
    }

    @Test
    fun blankTextIsDropped() {
        assertEquals(Exchange(null, null), latestExchange(listOf(msg(0, Role.USER, "  "), msg(1, Role.BOT, ""))))
    }
}
```

- [ ] **Step 3: Chạy, phải thất bại**

Run: `./gradlew.bat testDebugUnitTest --tests "*SuggestionsTest*" --tests "*TranscriptCardTest*"`
Expected: FAIL `Unresolved reference: VoiceSuggestions` / `latestExchange`.

- [ ] **Step 4: Tạo `SuggestionChips.kt`**

```kotlin
package com.example.vnculturevoicebot.ui.components

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import com.example.vnculturevoicebot.ui.theme.OnSurface
import com.example.vnculturevoicebot.ui.theme.Outline

/** Câu gợi ý chạm là hỏi ngay: văn hoá, lịch sử, pháp luật. */
val VoiceSuggestions = listOf(
    "Tết Nguyên Đán có ý nghĩa gì?",
    "Áo dài có từ khi nào?",
    "Trần Hưng Đạo là ai?",
    "Bánh chưng gắn với dịp nào?",
    "Tuổi kết hôn theo luật là bao nhiêu?",
)

/** Hàng chip cuộn ngang, nền trắng mờ để nổi trên nền ao sen. */
@Composable
fun SuggestionChips(
    onPick: (String) -> Unit,
    modifier: Modifier = Modifier,
) {
    LazyRow(
        modifier = modifier,
        contentPadding = PaddingValues(horizontal = 16.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        items(VoiceSuggestions) { text ->
            Surface(
                onClick = { onPick(text) },
                shape = RoundedCornerShape(999.dp),
                color = Color.White.copy(alpha = 0.82f),
                border = BorderStroke(1.dp, Outline),
            ) {
                Text(
                    text = text,
                    style = MaterialTheme.typography.labelLarge,
                    color = OnSurface,
                    modifier = Modifier.padding(horizontal = 14.dp, vertical = 9.dp),
                )
            }
        }
    }
}
```

- [ ] **Step 5: Tạo `TranscriptCard.kt`**

```kotlin
package com.example.vnculturevoicebot.ui.components

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.example.vnculturevoicebot.protocol.Role
import com.example.vnculturevoicebot.ui.ChatMessage
import com.example.vnculturevoicebot.ui.theme.Muted
import com.example.vnculturevoicebot.ui.theme.OnSurface

/** Câu hỏi và câu trả lời gần nhất; `null` là chưa có hoặc rỗng. */
data class Exchange(val user: String?, val bot: String?)

/**
 * Lấy lời gần nhất để hiện trên thẻ: lời người dùng mới nhất, kèm câu trả lời của bot
 * nếu bot nói sau đó. Khi người dùng đang nói câu mới thì ẩn câu trả lời cũ.
 */
fun latestExchange(messages: List<ChatMessage>): Exchange {
    val lastBot = messages.lastOrNull { it.role == Role.BOT }
    val lastUser = messages.lastOrNull { it.role == Role.USER }
    val userIsNewer = lastUser != null && (lastBot == null || lastUser.id > lastBot.id)
    return Exchange(
        user = lastUser?.text?.trim()?.takeIf { it.isNotEmpty() },
        bot = if (userIsNewer) null else lastBot?.text?.trim()?.takeIf { it.isNotEmpty() },
    )
}

/** Thẻ kính mờ hiện lời gần nhất; tự cuộn xuống khi chữ bot dài ra. */
@Composable
fun TranscriptCard(
    exchange: Exchange,
    modifier: Modifier = Modifier,
) {
    if (exchange.user == null && exchange.bot == null) return
    val scroll = rememberScrollState()
    LaunchedEffect(exchange.bot) { scroll.animateScrollTo(scroll.maxValue) }
    GlassSurface(modifier = modifier, shape = RoundedCornerShape(18.dp)) {
        Column(
            modifier = Modifier
                .heightIn(max = 150.dp)
                .verticalScroll(scroll)
                .padding(horizontal = 16.dp, vertical = 12.dp),
            horizontalAlignment = Alignment.Start,
        ) {
            exchange.user?.let {
                Text(text = it, style = MaterialTheme.typography.bodySmall, color = Muted)
            }
            if (exchange.user != null && exchange.bot != null) Spacer(Modifier.height(4.dp))
            exchange.bot?.let {
                Text(text = it, style = MaterialTheme.typography.bodyMedium, color = OnSurface)
            }
        }
    }
}
```

- [ ] **Step 6: Chạy test, phải qua**

Run: `./gradlew.bat testDebugUnitTest --tests "*SuggestionsTest*" --tests "*TranscriptCardTest*"`
Expected: PASS (5 test).

- [ ] **Step 7: Commit**

```bash
git add android/app/src
git commit -m "feat(android): hàng chip gợi ý và thẻ lời thoại kính mờ

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 6: Viết lại màn Nói chuyện

**Files:**
- Modify: `android/app/src/main/java/com/example/vnculturevoicebot/ui/VoiceScreen.kt`

Yêu cầu giữ nguyên: hàm `MessageBubble` (internal, `HistoryDetailScreen` đang dùng) và hàm `statusText`.

- [ ] **Step 1: Thay phần `VoiceScreen` và `VoiceContent`**

Thay toàn bộ nội dung từ `@Composable fun VoiceScreen(...)` đến hết `fun VoiceContent(...)` (giữ nguyên `fun statusText` và `internal fun MessageBubble` bên dưới) bằng đoạn sau. Cập nhật phần import cho khớp (xoá import không còn dùng như `LazyColumn`, `items`, `rememberLazyListState`, `PaddingValues`, `verticalScroll`, `rememberScrollState`, `MascotImage`, `LaunchedEffect`, `Background`, `TextAlign`, `widthIn` nếu `MessageBubble` không dùng; giữ `widthIn` vì `MessageBubble` dùng nó; thêm import cho `remember`, `mutableStateOf`, `setValue`, `AvatarStage`, `SuggestionChips`, `TranscriptCard`, `latestExchange`, `GlassSurface`, `navigationBarsPadding` nếu cần).

```kotlin
/** Hằng số bố cục màn Nói chuyện; chỉnh ở đây khi thử trên máy. */
private object VoiceLayout {
    /** Chừa chỗ cho pill trạng thái phía trên nhân vật. */
    val AvatarTopInset = 56.dp

    /** Chân nhân vật cách đáy vùng nội dung bấy nhiêu; thân dưới nằm sau chip và thẻ kính mờ. */
    val AvatarBottomInset = 170.dp
}

@Composable
fun VoiceScreen(viewModel: VoiceViewModel) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val context = LocalContext.current
    var pendingAsk by remember { mutableStateOf<String?>(null) }
    val permissionLauncher = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        val question = pendingAsk
        pendingAsk = null
        if (granted) {
            if (question != null) viewModel.ask(question) else viewModel.start()
        }
    }

    fun hasMicPermission() = ContextCompat.checkSelfPermission(context, Manifest.permission.RECORD_AUDIO) ==
        PackageManager.PERMISSION_GRANTED

    VoiceContent(
        state = state,
        onToggle = {
            if (state.sessionActive || hasMicPermission()) viewModel.toggle()
            else permissionLauncher.launch(Manifest.permission.RECORD_AUDIO)
        },
        onAsk = { question ->
            if (state.sessionActive || hasMicPermission()) {
                viewModel.ask(question)
            } else {
                pendingAsk = question
                permissionLauncher.launch(Manifest.permission.RECORD_AUDIO)
            }
        },
    )
}

@Composable
fun VoiceContent(
    state: UiState,
    onToggle: () -> Unit,
    onAsk: (String) -> Unit,
) {
    val isError = state.phase == Phase.ERROR
    val buttonColor = if (state.sessionActive) Lotus else PrimaryStrong
    val showChips = state.phase == Phase.IDLE || state.phase == Phase.LISTENING || state.phase == Phase.ERROR

    Box(modifier = Modifier.fillMaxSize()) {
        AvatarStage(
            pose = state.mascot.toPose(),
            topInset = VoiceLayout.AvatarTopInset,
            bottomInset = VoiceLayout.AvatarBottomInset,
        )

        Column(
            modifier = Modifier
                .fillMaxSize()
                .statusBarsPadding(),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Spacer(Modifier.height(14.dp))
            StatusPill(text = statusText(state.phase), isError = isError)

            Spacer(Modifier.weight(1f))

            state.error?.let {
                GlassSurface(
                    modifier = Modifier.padding(horizontal = 20.dp),
                    shape = RoundedCornerShape(14.dp),
                ) {
                    Box(modifier = Modifier.padding(horizontal = 14.dp, vertical = 8.dp)) { MessageText(error = it) }
                }
                Spacer(Modifier.height(10.dp))
            }

            if (showChips) {
                SuggestionChips(onPick = onAsk, modifier = Modifier.fillMaxWidth())
                Spacer(Modifier.height(10.dp))
            }

            TranscriptCard(
                exchange = latestExchange(state.messages),
                modifier = Modifier
                    .padding(horizontal = 20.dp)
                    .fillMaxWidth(),
            )

            MicButton(
                active = state.sessionActive,
                color = buttonColor,
                label = when {
                    state.sessionActive -> "Dừng"
                    state.phase == Phase.ERROR -> "Thử lại"
                    else -> "Nói"
                },
                onClick = onToggle,
                modifier = Modifier.padding(top = 10.dp, bottom = 16.dp),
            )
        }
    }
}

@Composable
private fun StatusPill(text: String, isError: Boolean) {
    GlassSurface(shape = RoundedCornerShape(999.dp)) {
        Row(
            modifier = Modifier.padding(horizontal = 14.dp, vertical = 6.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Box(
                modifier = Modifier
                    .size(8.dp)
                    .clip(CircleShape)
                    .background(if (isError) Danger else Primary),
            )
            Text(
                text = text,
                style = MaterialTheme.typography.labelMedium,
                color = if (isError) Danger else OnSurface,
            )
        }
    }
}

@Composable
private fun MicButton(
    active: Boolean,
    color: Color,
    label: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Box(
        modifier = modifier
            .size(86.dp)
            .clip(CircleShape)
            .background(color.copy(alpha = 0.18f)),
        contentAlignment = Alignment.Center,
    ) {
        Surface(
            onClick = onClick,
            shape = CircleShape,
            color = color,
            shadowElevation = 4.dp,
            modifier = Modifier.size(72.dp),
        ) {
            Box(contentAlignment = Alignment.Center) {
                Icon(
                    imageVector = if (active) AppIcons.Square else AppIcons.Mic,
                    contentDescription = label,
                    tint = Color.White,
                    modifier = Modifier.size(if (active) 26.dp else 30.dp),
                )
            }
        }
    }
}
```

- [ ] **Step 2: Biên dịch và chạy toàn bộ test**

Run: `./gradlew.bat testDebugUnitTest assembleRelease`
Expected: BUILD SUCCESSFUL, 148 test pass, 0 failures (125 cũ + 1 Task 2 + 14 Task 3 + 3 Task 4 + 5 Task 5). Nếu biên dịch lỗi import, sửa import cho khớp, không đổi logic.

- [ ] **Step 3: Lint**

Run: `./gradlew.bat lintDebug`
Expected: 0 error (cảnh báo được chấp nhận).

- [ ] **Step 4: Commit**

```bash
git add android/app/src
git commit -m "feat(android): màn Nói chuyện toàn màn với cô Hương, chip gợi ý và thẻ lời thoại

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 7: Kiểm chứng, deploy và thử tay (Claude làm cùng người dùng)

Không giao agy.

- [ ] **Step 1: Claude kiểm lại độc lập** — `git log --oneline`, `git diff` từng commit, chạy `pytest` backend (221 test) và `./gradlew.bat testDebugUnitTest assembleRelease lintDebug` ở `android`. Báo số test thật.
- [ ] **Step 2: Deploy backend** — `bash deploy/ship.sh`, kiểm `https://voicebot.sonktx.io.vn/health` là `{"status":"ok"}`. Thử WebSocket thật bằng một client ngắn gửi `{"type":"text","text":"Tết Nguyên Đán có ý nghĩa gì?"}` và kiểm có `transcript` của user rồi âm thanh trả lời.
- [ ] **Step 3: Cài APK release lên Poco** (`adb install -r android\app\build\outputs\apk\release\app-release.apk`; nếu máy `offline`/`unauthorized` thì `adb kill-server` rồi chờ `device`).
- [ ] **Step 4: Người dùng chạy danh sách kiểm:**
  1. Mở tab Trò chuyện: nền ao sen, cô Hương phủ gần hết màn, **nón lá nằm trọn khung**, pill "Bấm Nói…" phía trên, hàng chip phía dưới.
  2. Cô đứng yên có thở và đung đưa nhẹ, không giật.
  3. Bấm một chip khi chưa có phiên: xin quyền micro lần đầu, phiên mở, câu hỏi hiện trong thẻ và cô trả lời bằng giọng; câu hỏi có trong tab Lịch sử.
  4. Bấm Nói rồi hỏi bằng giọng: cô đổi dáng theo trạng thái (Chào lúc đầu → Lắng nghe → Suy nghĩ khi tra cứu → Đang nói), có nhún và mờ chéo khi đổi dáng.
  5. Nói "cảm ơn cô nhé": cô vui mừng khoảng 2 giây.
  6. Cắt mạng hoặc tắt server: cô ngại ngùng và có thông báo lỗi.
  7. Xoay máy, cỡ chữ lớn, thanh 3 tab vẫn đúng; chuyển tab khi đang nói không crash.
  8. Có thấy giật hay nóng máy khi để màn hình này 2 phút không.
- [ ] **Step 5: Chỉnh theo phản hồi** — hằng số bố cục nằm ở `VoiceLayout` (`AvatarTopInset`, `AvatarBottomInset`) và `AvatarLayout.TARGET_WIDTH_FRACTION`. Nếu cô bị che quá nhiều bởi chip và thẻ thì tăng `AvatarBottomInset`; nếu còn nhỏ thì giảm; commit riêng `fix(android): chỉnh bố cục màn Nói chuyện`.
- [ ] **Step 6: Cập nhật tài liệu** — ghi trạng thái Plan 9 vào memory `voicebot-project.md`; tạo Plan 10 (chớp mắt và miệng) nếu người dùng muốn.

---

## Tự kiểm lại plan so với spec

**Phủ spec (mục 5, 6):** nền ao sen và 6 dáng (Task 4 + tài nguyên có sẵn); `AvatarStage` cỡ ~75–78%, nón trọn khung bằng `AvatarLayout` (Task 4); `MascotState` suy ra từ trạng thái + "Chào" lúc đầu phiên (Task 3); "Vui mừng" khi cảm ơn/khen, giữ ~2 giây (Task 3); thở, đung đưa, nhún, mờ chéo (Task 4); pill trạng thái kính mờ, chip gợi ý, thẻ kính mờ, nút micro/dừng, thanh 3 tab (Task 5–6, thanh tab có sẵn từ plan 8); tin nhắn WS `text` ≤ 500 ký tự, chuẩn hoá khoảng trắng, rỗng bị bỏ, `InputTranscript` cho recorder và app (Task 1–2). **Lệch có chủ ý:** chớp mắt, miệng theo âm lượng và chế độ debug khung căn chỉnh chuyển sang Plan 10; sóng âm trong pill ("Đang nói + sóng âm") chưa làm vì cùng nhóm với lấy âm lượng phát.

**Quét chỗ trống:** không có "TBD/TODO"; mọi bước code đều có mã đầy đủ.

**Nhất quán kiểu:** `MascotState`/`mascotStateFor`/`isThanks`/`toPose` (Task 3) được dùng ở Task 6; `UiState.mascot`, `UiState.greeting`, `UiState.happy`, `VoiceViewModel.ask` (Task 3) được `VoiceScreen` gọi ở Task 6; `AvatarLayout.size`/`POSE_ASPECT`/`TARGET_WIDTH_FRACTION` (Task 4) khớp test; `Exchange`/`latestExchange`/`TranscriptCard` và `VoiceSuggestions`/`SuggestionChips` (Task 5) khớp với Task 6; `FakeConnection.sentTexts` (Task 2) dùng ở Task 3; `FakeLive.sent_text` (Task 1) dùng trong test.
