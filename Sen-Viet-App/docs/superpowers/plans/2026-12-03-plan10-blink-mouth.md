# Plan 10: Chớp mắt, miệng nhép theo giọng và sóng âm Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. Trong dự án này việc code được giao cho `agy` (xem "Cách thực thi").

**Goal:** Hoàn tất chuyển động "mức B" của cô Hương: chớp mắt ngẫu nhiên 3–5 giây, miệng nhép theo độ lớn giọng bot, và sóng âm trong pill trạng thái khi cô đang nói.

**Architecture:** Sáu dáng đều sinh từ một mẫu đầu nên mắt, mũi, miệng nằm **cùng toạ độ** trong ảnh 675×1097. Vì vậy chớp mắt và nhép miệng làm bằng **mảnh ghép nhỏ** (mắt nhắm lấy từ dáng Chào, bốn mức miệng lấy từ Chào, Lắng nghe, Đang nói, Vui mừng) dán chồng lên dáng hiện tại ở đúng toạ độ, nằm trong cùng lớp chuyển động nên đung đưa theo cô. Độ lớn giọng đo theo cửa sổ 40 ms trên **đồng hồ phát lại** (Live gửi mỗi đoạn dài khoảng 360 ms, đo theo đoạn thì miệng đứng yên), phát ra từ `AndroidVoiceAudio` qua `outputLevel`.

**Tech Stack:** Kotlin, Jetpack Compose (animation-core), JUnit + kotlinx-coroutines-test. Không thêm thư viện.

**Đã làm sẵn (Claude, commit 0fc458b):** sáu mảnh ghép `android/app/src/main/res/drawable-nodpi/mascot_{blink_left,blink_right,mouth_closed,mouth_small,mouth_open,mouth_wide}.webp` (khoảng 1 KB mỗi mảnh, cạnh làm mờ 5 px) và script sinh chúng `tools/mascot/make_face_patches.py`. Kích thước mảnh: `blink_left` 110×83, `blink_right` 102×83, bốn mảnh miệng 100×62. Dán thử lên bốn dáng mắt mở và bốn mức miệng đã xem bằng mắt: khít, tự nhiên.

**Số đo đã dùng để đặt ngưỡng:** cho Live nói thử 3 câu rồi đo RMS (chuẩn hoá 0..1) theo cửa sổ 40 ms: phân vị 5/25/50/75/90/99 là 0,001 / 0,056 / 0,157 / 0,221 / 0,272 / 0,338. Mỗi đoạn Live gửi nặng khoảng 17,3 KB (360 ms), nên phải chia nhỏ.

**Cách thực thi:** giao `agy -p "<prompt>" --model gemini-4-neon-high --dangerously-skip-permissions` chạy nền, 2 lượt: **Lượt A** = Task 1, 2, 3 (logic thuần và đường lấy âm lượng, có test); **Lượt B** = Task 4, 5 (giao diện Compose). Mỗi task một commit, dừng và báo cáo nếu kết quả bất ngờ, không đụng `docs/`, không in hay commit bí mật. Task 6 do Claude làm (build, cài máy, chỉnh ngưỡng cùng người dùng).

---

## Cấu trúc tệp

Đường dẫn Android: `android/app/src/main/java/com/example/vnculturevoicebot/...`; test: `android/app/src/test/java/com/example/vnculturevoicebot/...`.

| Tệp | Việc |
|---|---|
| `audio/PcmLevel.kt` (mới) | RMS của PCM 16-bit (thuần) |
| `audio/LevelTimeline.kt` (mới) | xếp mức âm lượng theo cửa sổ 40 ms lên đồng hồ phát lại (thuần) |
| `audio/VoiceAudio.kt` (sửa) | thêm `outputLevel: Flow<Float>` |
| `audio/AndroidVoiceAudio.kt` (sửa) | cấp `LevelTimeline`, phát mức mỗi 40 ms |
| `ui/VoiceViewModel.kt` (sửa) | `outputLevel` chuyển tiếp từ `VoiceAudio` |
| `ui/components/FaceMotion.kt` (mới) | `MouthShape`, `mouthShapeFor`, `MouthSmoother`, chớp mắt, `FaceMap` toạ độ mảnh, `barFractions` (thuần) |
| `ui/components/AvatarStage.kt` (sửa) | lớp mảnh ghép chớp mắt và miệng |
| `ui/components/LevelBars.kt` (mới) | cột sóng âm trong pill |
| `ui/VoiceScreen.kt` (sửa) | nối `outputLevel` vào sân khấu và pill |
| `ui/Fakes.kt` (test, sửa) | `FakeAudio.outputLevel` |

---

### Task 1: Đo âm lượng và đồng hồ phát lại (thuần)

**Files:**
- Create: `audio/PcmLevel.kt`, `audio/LevelTimeline.kt`
- Test: `audio/PcmLevelTest.kt`, `audio/LevelTimelineTest.kt` (trong thư mục test tương ứng)

- [ ] **Step 1: Viết test thất bại cho `PcmLevel`**

```kotlin
package com.example.vnculturevoicebot.audio

import kotlin.math.PI
import kotlin.math.sin
import org.junit.Assert.assertEquals
import org.junit.Test

internal fun pcmOf(samples: List<Int>): ByteArray {
    val out = ByteArray(samples.size * 2)
    samples.forEachIndexed { i, s ->
        out[i * 2] = (s and 0xFF).toByte()
        out[i * 2 + 1] = ((s shr 8) and 0xFF).toByte()
    }
    return out
}

class PcmLevelTest {
    @Test
    fun silenceIsZero() {
        assertEquals(0f, PcmLevel.rms(pcmOf(List(480) { 0 })), 1e-6f)
        assertEquals(0f, PcmLevel.rms(ByteArray(0)), 1e-6f)
    }

    @Test
    fun fullScaleSquareWaveIsAboutOne() {
        assertEquals(1f, PcmLevel.rms(pcmOf(List(480) { if (it % 2 == 0) 32767 else -32768 })), 0.01f)
    }

    @Test
    fun halfAmplitudeSineIsAboutPointThreeFiveFour() {
        val samples = List(2400) { (16384 * sin(2 * PI * it / 48.0)).toInt() }
        assertEquals(0.3536f, PcmLevel.rms(pcmOf(samples)), 0.01f)
    }

    @Test
    fun trailingOddByteIsIgnored() {
        val even = pcmOf(List(100) { 8000 })
        assertEquals(PcmLevel.rms(even), PcmLevel.rms(even + byteArrayOf(0x7F)), 1e-6f)
    }

    @Test
    fun honorsOffsetAndLength() {
        val pcm = pcmOf(List(100) { 0 } + List(100) { 16384 })
        assertEquals(0f, PcmLevel.rms(pcm, offset = 0, length = 200), 1e-6f)
        assertEquals(0.5f, PcmLevel.rms(pcm, offset = 200, length = 200), 0.01f)
    }
}
```

- [ ] **Step 2: Chạy, phải thất bại**

Run (từ `android`): `./gradlew.bat testDebugUnitTest --tests "*PcmLevelTest*"`
Expected: FAIL `Unresolved reference: PcmLevel`.

- [ ] **Step 3: Tạo `audio/PcmLevel.kt`**

```kotlin
package com.example.vnculturevoicebot.audio

import kotlin.math.sqrt

object PcmLevel {
    /**
     * RMS của PCM 16-bit little-endian mono, chuẩn hoá về 0..1 (1 = biên độ tối đa).
     * Byte lẻ ở cuối bị bỏ qua. `offset` và `length` tính theo byte.
     */
    fun rms(pcm: ByteArray, offset: Int = 0, length: Int = pcm.size - offset): Float {
        val samples = length.coerceAtMost(pcm.size - offset) / 2
        if (samples <= 0) return 0f
        var sumSquares = 0.0
        for (i in 0 until samples) {
            val index = offset + i * 2
            val sample = (pcm[index].toInt() and 0xFF) or (pcm[index + 1].toInt() shl 8)
            val normalized = sample / 32768.0
            sumSquares += normalized * normalized
        }
        return sqrt(sumSquares / samples).toFloat()
    }
}
```

- [ ] **Step 4: Chạy lại, phải qua**

Run: `./gradlew.bat testDebugUnitTest --tests "*PcmLevelTest*"`
Expected: PASS (5 test).

- [ ] **Step 5: Viết test thất bại cho `LevelTimeline`**

```kotlin
package com.example.vnculturevoicebot.audio

import org.junit.Assert.assertEquals
import org.junit.Test

class LevelTimelineTest {
    /** Mỗi cửa sổ 40 ms ở 24 kHz = 960 mẫu = 1920 byte; mỗi phần tử của `amplitudes` là một cửa sổ có biên độ không đổi. */
    private fun chunk(vararg amplitudes: Int): ByteArray =
        amplitudes.flatMap { pcmOf(List(960) { _ -> it }).toList() }.toByteArray()

    private fun level(amplitude: Int) = amplitude / 32768f

    @Test
    fun levelFollowsWindowsInTime() {
        val timeline = LevelTimeline()
        timeline.onChunk(nowMs = 1_000, pcm = chunk(8_000, 16_000, 24_000))

        assertEquals(level(8_000), timeline.levelAt(1_000), 0.001f)
        assertEquals(level(8_000), timeline.levelAt(1_039), 0.001f)
        assertEquals(level(16_000), timeline.levelAt(1_040), 0.001f)
        assertEquals(level(24_000), timeline.levelAt(1_080), 0.001f)
    }

    @Test
    fun zeroOutsideTheBufferedAudio() {
        val timeline = LevelTimeline()
        assertEquals(0f, timeline.levelAt(500), 0f)
        timeline.onChunk(nowMs = 1_000, pcm = chunk(8_000))
        assertEquals(0f, timeline.levelAt(999), 0f)
        assertEquals(0f, timeline.levelAt(1_040), 0f)
    }

    @Test
    fun chunksQueueBackToBackWhileAnotherIsStillPlaying() {
        val timeline = LevelTimeline()
        timeline.onChunk(nowMs = 1_000, pcm = chunk(8_000, 8_000, 8_000)) // phát 1000..1120
        timeline.onChunk(nowMs = 1_020, pcm = chunk(20_000))               // xếp sau, phát 1120..1160

        assertEquals(level(8_000), timeline.levelAt(1_100), 0.001f)
        assertEquals(level(20_000), timeline.levelAt(1_120), 0.001f)
        assertEquals(0f, timeline.levelAt(1_160), 0f)
    }

    @Test
    fun chunkAfterAGapStartsWhenItArrives() {
        val timeline = LevelTimeline()
        timeline.onChunk(nowMs = 1_000, pcm = chunk(8_000))
        timeline.onChunk(nowMs = 5_000, pcm = chunk(12_000))

        assertEquals(level(12_000), timeline.levelAt(5_000), 0.001f)
        assertEquals(0f, timeline.levelAt(3_000), 0f)
    }

    @Test
    fun resetForgetsEverything() {
        val timeline = LevelTimeline()
        timeline.onChunk(nowMs = 1_000, pcm = chunk(8_000, 8_000))
        timeline.reset()
        assertEquals(0f, timeline.levelAt(1_000), 0f)

        timeline.onChunk(nowMs = 1_010, pcm = chunk(16_000))
        assertEquals(level(16_000), timeline.levelAt(1_010), 0.001f)
    }
}
```

- [ ] **Step 6: Chạy, phải thất bại**

Run: `./gradlew.bat testDebugUnitTest --tests "*LevelTimelineTest*"`
Expected: FAIL `Unresolved reference: LevelTimeline`.

- [ ] **Step 7: Tạo `audio/LevelTimeline.kt`**

```kotlin
package com.example.vnculturevoicebot.audio

/**
 * Xếp độ lớn giọng bot theo cửa sổ [windowMs] lên "đồng hồ phát lại" để miệng nhép đúng lúc nghe thấy.
 *
 * Live gửi mỗi đoạn dài hàng trăm mili giây và gửi nhanh hơn thời gian thực, nên mỗi đoạn được cắt thành
 * các cửa sổ nhỏ; cửa sổ đầu của đoạn mới bắt đầu ngay khi đoạn trước phát xong (hoặc ngay khi đoạn đến nếu
 * đang im). `levelAt` trả mức của cửa sổ đang phát tại thời điểm hỏi.
 */
class LevelTimeline(
    private val windowMs: Int = 40,
    private val sampleRate: Int = 24_000,
) {
    private class Window(val startMs: Long, val level: Float)

    private val windows = ArrayDeque<Window>()
    private var endMs = 0L

    @Synchronized
    fun onChunk(nowMs: Long, pcm: ByteArray) {
        val bytesPerWindow = sampleRate * windowMs / 1000 * 2
        var start = maxOf(nowMs, endMs)
        var offset = 0
        while (offset < pcm.size) {
            val length = minOf(bytesPerWindow, pcm.size - offset)
            windows.addLast(Window(start, PcmLevel.rms(pcm, offset, length)))
            start += windowMs
            offset += length
        }
        endMs = start
    }

    @Synchronized
    fun levelAt(nowMs: Long): Float {
        while (windows.size > 1 && windows[1].startMs <= nowMs) windows.removeFirst()
        val current = windows.firstOrNull() ?: return 0f
        return if (nowMs >= current.startMs && nowMs < current.startMs + windowMs) current.level else 0f
    }

    @Synchronized
    fun reset() {
        windows.clear()
        endMs = 0L
    }
}
```

- [ ] **Step 8: Chạy lại, phải qua**

Run: `./gradlew.bat testDebugUnitTest --tests "*LevelTimelineTest*"`
Expected: PASS (5 test).

- [ ] **Step 9: Commit**

```bash
git add android/app/src
git commit -m "feat(android): đo độ lớn giọng theo cửa sổ 40 ms trên đồng hồ phát lại

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 2: Đưa `outputLevel` ra khỏi lớp âm thanh

**Files:**
- Modify: `audio/VoiceAudio.kt`, `audio/AndroidVoiceAudio.kt`, `ui/VoiceViewModel.kt`
- Modify (test): `ui/Fakes.kt`
- Test: `ui/VoiceViewModelLevelTest.kt` (mới)

- [ ] **Step 1: Viết test thất bại**

Trước tiên thêm vào `ui/Fakes.kt` (test), trong `class FakeAudio`, các import `kotlinx.coroutines.flow.MutableSharedFlow` và phần sau (dưới `var stops = 0`):

```kotlin
    val levels = MutableSharedFlow<Float>(extraBufferCapacity = 16)
    override val outputLevel: Flow<Float> = levels
```

Tạo `ui/VoiceViewModelLevelTest.kt`:

```kotlin
package com.example.vnculturevoicebot.ui

import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.launch
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class VoiceViewModelLevelTest {
    private val dispatcher = UnconfinedTestDispatcher()

    @get:Rule
    val mainRule = MainDispatcherRule(dispatcher)

    @Test
    fun outputLevelForwardsTheAudioLevels() = runTest(dispatcher) {
        val audio = FakeAudio()
        val vm = VoiceViewModel(FakeConnector(), audio, FakeTokens())
        val seen = mutableListOf<Float>()
        val job = launch { vm.outputLevel.toList(seen) }

        audio.levels.emit(0.25f)
        audio.levels.emit(0.5f)

        assertEquals(listOf(0.25f, 0.5f), seen)
        job.cancel()
    }
}
```

- [ ] **Step 2: Chạy, phải thất bại**

Run: `./gradlew.bat testDebugUnitTest --tests "*VoiceViewModelLevelTest*"`
Expected: FAIL (không biên dịch: `outputLevel` chưa có).

- [ ] **Step 3: Cài đặt**

`audio/VoiceAudio.kt`: thêm vào interface, dưới `fun stop()`:

```kotlin

    /**
     * Độ lớn (0..1, RMS cửa sổ 40 ms) của âm thanh bot đang được phát, cập nhật mỗi 40 ms khi đang phát;
     * dùng để nhép miệng và vẽ sóng âm. Phát giá trị 0 khi im.
     */
    val outputLevel: Flow<Float>
```

`ui/VoiceViewModel.kt`: thêm import `kotlinx.coroutines.flow.Flow` và trong class, ngay dưới `val state: StateFlow<UiState> = _state.asStateFlow()`:

```kotlin

    /** Độ lớn giọng bot đang phát, cho nhép miệng và sóng âm (không đưa vào [UiState] để khỏi vẽ lại cả màn). */
    val outputLevel: Flow<Float> get() = audio.outputLevel
```

`audio/AndroidVoiceAudio.kt` (giữ nguyên mọi thứ khác):
1. Thêm import: `android.os.SystemClock`, `kotlinx.coroutines.channels.BufferOverflow`, `kotlinx.coroutines.delay`, `kotlinx.coroutines.flow.MutableSharedFlow`.
2. Thêm trường dưới dòng `private var playbackJob: Job? = null`:

```kotlin
    private val timeline = LevelTimeline()
    private val levels = MutableSharedFlow<Float>(extraBufferCapacity = 16, onBufferOverflow = BufferOverflow.DROP_OLDEST)
    private var levelJob: Job? = null

    override val outputLevel: kotlinx.coroutines.flow.Flow<Float> = levels
```

3. Thay `override fun play(pcm: ByteArray)` bằng:

```kotlin
    override fun play(pcm: ByteArray) {
        timeline.onChunk(SystemClock.elapsedRealtime(), pcm)
        playbackQueue.trySend(pcm)
    }
```

4. Trong `flushPlayback()`, thêm dòng `timeline.reset()` ngay đầu thân hàm.
5. Trong `stop()`, thêm ngay đầu thân hàm:

```kotlin
        levelJob?.cancel()
        levelJob = null
        timeline.reset()
        levels.tryEmit(0f)
```

6. Trong `startPlayback(...)`, ngay trước dòng `playbackJob = scope.launch(start = CoroutineStart.ATOMIC) {` thêm:

```kotlin
        levelJob?.cancel()
        levelJob = scope.launch {
            while (isActive) {
                levels.tryEmit(timeline.levelAt(SystemClock.elapsedRealtime() - OUTPUT_LATENCY_MS))
                delay(LEVEL_TICK_MS)
            }
        }
```

7. Trong `companion object` thêm:

```kotlin
        /** Độ trễ từ lúc xếp hàng tới lúc loa phát ra tiếng; chỉnh khi miệng nhép lệch so với giọng. */
        const val OUTPUT_LATENCY_MS = 120L
        const val LEVEL_TICK_MS = 40L
```

- [ ] **Step 4: Chạy toàn bộ test**

Run: `./gradlew.bat testDebugUnitTest assembleDebug`
Expected: BUILD SUCCESSFUL, 159 test pass (148 + 10 Task 1 + 1).

- [ ] **Step 5: Commit**

```bash
git add android/app/src
git commit -m "feat(android): phát độ lớn giọng bot qua outputLevel

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 3: Logic chuyển động khuôn mặt (thuần)

**Files:**
- Create: `ui/components/FaceMotion.kt`
- Test: `ui/components/FaceMotionTest.kt`

- [ ] **Step 1: Viết test thất bại**

```kotlin
package com.example.vnculturevoicebot.ui.components

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class FaceMotionTest {
    @Test
    fun mouthShapeFollowsThresholds() {
        assertEquals(MouthShape.CLOSED, mouthShapeFor(0f))
        assertEquals(MouthShape.CLOSED, mouthShapeFor(0.029f))
        assertEquals(MouthShape.SMALL, mouthShapeFor(0.03f))
        assertEquals(MouthShape.SMALL, mouthShapeFor(0.099f))
        assertEquals(MouthShape.OPEN, mouthShapeFor(0.10f))
        assertEquals(MouthShape.OPEN, mouthShapeFor(0.219f))
        assertEquals(MouthShape.WIDE, mouthShapeFor(0.22f))
        assertEquals(MouthShape.WIDE, mouthShapeFor(1f))
    }

    @Test
    fun smootherAttackIsInstant() {
        val smoother = MouthSmoother(decay = 0.5f)
        assertEquals(0.2f, smoother.next(0.2f), 1e-6f)
        assertEquals(0.4f, smoother.next(0.4f), 1e-6f)
    }

    @Test
    fun smootherDecaysAndResets() {
        val smoother = MouthSmoother(decay = 0.5f)
        smoother.next(0.4f)
        assertEquals(0.2f, smoother.next(0f), 1e-6f)
        assertEquals(0.1f, smoother.next(0f), 1e-6f)
        smoother.reset()
        assertEquals(0f, smoother.next(0f), 1e-6f)
    }

    @Test
    fun blinkDelayStaysBetweenThreeAndFiveSeconds() {
        assertEquals(3_000L, blinkDelayMs(0f))
        assertEquals(4_000L, blinkDelayMs(0.5f))
        assertEquals(5_000L, blinkDelayMs(1f))
        assertEquals(3_000L, blinkDelayMs(-1f))
        assertEquals(5_000L, blinkDelayMs(2f))
    }

    @Test
    fun onlyOpenEyedPosesBlink() {
        assertTrue(MascotPose.LISTEN.canBlink())
        assertTrue(MascotPose.THINK.canBlink())
        assertTrue(MascotPose.SPEAK.canBlink())
        assertTrue(MascotPose.SORRY.canBlink())
        assertFalse(MascotPose.GREET.canBlink())
        assertFalse(MascotPose.HAPPY.canBlink())
    }

    @Test
    fun patchRectsMatchTheAssetSizes() {
        assertEquals(110, FaceMap.EYE_LEFT.width)
        assertEquals(83, FaceMap.EYE_LEFT.height)
        assertEquals(102, FaceMap.EYE_RIGHT.width)
        assertEquals(83, FaceMap.EYE_RIGHT.height)
        assertEquals(100, FaceMap.MOUTH.width)
        assertEquals(62, FaceMap.MOUTH.height)
    }

    @Test
    fun fractionsAreInsideThePose() {
        listOf(FaceMap.EYE_LEFT, FaceMap.EYE_RIGHT, FaceMap.MOUTH).forEach { rect ->
            assertTrue(rect.leftFraction in 0f..1f)
            assertTrue(rect.topFraction in 0f..1f)
            assertTrue(rect.leftFraction + rect.widthFraction <= 1f)
            assertTrue(rect.topFraction + rect.heightFraction <= 1f)
        }
        assertEquals(195f / 675f, FaceMap.EYE_LEFT.leftFraction, 1e-6f)
        assertEquals(396f / 1097f, FaceMap.MOUTH.topFraction, 1e-6f)
    }
}
```

- [ ] **Step 2: Chạy, phải thất bại**

Run: `./gradlew.bat testDebugUnitTest --tests "*FaceMotionTest*"`
Expected: FAIL `Unresolved reference: MouthShape`.

- [ ] **Step 3: Tạo `ui/components/FaceMotion.kt`**

```kotlin
package com.example.vnculturevoicebot.ui.components

import kotlin.math.max

/** Bốn mức mở miệng, khớp bốn mảnh `mascot_mouth_*`. */
enum class MouthShape { CLOSED, SMALL, OPEN, WIDE }

/**
 * Đổi độ lớn giọng (RMS cửa sổ 40 ms, 0..1) thành mức mở miệng.
 * Ngưỡng chọn từ số đo giọng Live: phân vị 25/50/75 là 0,056 / 0,157 / 0,221.
 * Chỉnh ở đây nếu miệng trông mở quá nhiều hoặc quá ít.
 */
fun mouthShapeFor(level: Float): MouthShape = when {
    level < 0.03f -> MouthShape.CLOSED
    level < 0.10f -> MouthShape.SMALL
    level < 0.22f -> MouthShape.OPEN
    else -> MouthShape.WIDE
}

/** Làm mượt: mở ngay khi to lên, khép dần khi nhỏ đi (`decay` mỗi lần gọi). */
class MouthSmoother(private val decay: Float = 0.6f) {
    private var value = 0f

    fun next(level: Float): Float {
        value = max(level, value * decay)
        return value
    }

    fun reset() {
        value = 0f
    }
}

/** Sau khoảng im này (ms) mà không có mức mới thì khép miệng và hạ sóng âm. */
const val LEVEL_SILENCE_MS = 160L

const val BLINK_DURATION_MS = 140L

/** Khoảng chờ tới lần chớp kế tiếp: 3–5 giây. `random` thuộc 0..1. */
fun blinkDelayMs(random: Float): Long = 3_000L + (random.coerceIn(0f, 1f) * 2_000f).toLong()

/** Dáng Chào và Vui mừng đã nhắm mắt sẵn, không cần chớp. */
fun MascotPose.canBlink(): Boolean = when (this) {
    MascotPose.LISTEN, MascotPose.THINK, MascotPose.SPEAK, MascotPose.SORRY -> true
    MascotPose.GREET, MascotPose.HAPPY -> false
}

/** Hình chữ nhật theo điểm ảnh của ảnh dáng (675 x 1097). */
data class FaceRect(val left: Int, val top: Int, val right: Int, val bottom: Int) {
    val width: Int get() = right - left
    val height: Int get() = bottom - top
    val leftFraction: Float get() = left.toFloat() / FaceMap.POSE_WIDTH_PX
    val topFraction: Float get() = top.toFloat() / FaceMap.POSE_HEIGHT_PX
    val widthFraction: Float get() = width.toFloat() / FaceMap.POSE_WIDTH_PX
    val heightFraction: Float get() = height.toFloat() / FaceMap.POSE_HEIGHT_PX
}

/**
 * Vị trí mảnh ghép trên ảnh dáng. Phải khớp `tools/mascot/make_face_patches.py`
 * (sáu dáng cùng một mẫu đầu nên mắt, miệng nằm cùng toạ độ ở mọi dáng).
 */
object FaceMap {
    const val POSE_WIDTH_PX = 675
    const val POSE_HEIGHT_PX = 1097

    val EYE_LEFT = FaceRect(195, 303, 305, 386)
    val EYE_RIGHT = FaceRect(380, 303, 482, 386)
    val MOUTH = FaceRect(288, 396, 388, 458)
}
```

- [ ] **Step 4: Chạy lại, phải qua**

Run: `./gradlew.bat testDebugUnitTest --tests "*FaceMotionTest*"`
Expected: PASS (7 test).

- [ ] **Step 5: Commit**

```bash
git add android/app/src
git commit -m "feat(android): logic chớp mắt, mức mở miệng và toạ độ mảnh ghép

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 4: Lớp mảnh ghép trên nhân vật

**Files:**
- Modify: `ui/components/AvatarStage.kt`, `ui/VoiceScreen.kt`

- [ ] **Step 1: Sửa `AvatarStage.kt`**

(a) Thêm import: `androidx.annotation.DrawableRes`, `androidx.compose.animation.core.animateFloatAsState`, `androidx.compose.foundation.layout.offset`, `androidx.compose.runtime.mutableStateOf`, `androidx.compose.runtime.setValue`, `androidx.compose.ui.draw.alpha`, `kotlinx.coroutines.delay`, `kotlinx.coroutines.flow.Flow`, `kotlinx.coroutines.flow.collectLatest`, `kotlinx.coroutines.flow.emptyFlow`, `kotlin.random.Random`.

(b) Đổi chữ ký `AvatarStage` thêm tham số `mouthLevel: Flow<Float> = emptyFlow()` (sau `bottomInset`), ghi chú KDoc `@param mouthLevel độ lớn giọng bot, dùng để nhép miệng khi dáng Đang nói.` và truyền xuống: `MascotMotion(pose = pose, mouthLevel = mouthLevel, modifier = ...)`.

(c) Đổi chữ ký `MascotMotion` thành `private fun MascotMotion(pose: MascotPose, mouthLevel: Flow<Float>, modifier: Modifier = Modifier)` và trong `Box(modifier = modifier.graphicsLayer {...})`, ngay sau khối `Crossfade(...) { ... }` thêm:

```kotlin
        FaceOverlays(pose = pose, mouthLevel = mouthLevel, modifier = Modifier.fillMaxSize())
```

(d) Thêm cuối tệp:

```kotlin
/**
 * Mảnh ghép chớp mắt và miệng nhép, nằm trong cùng lớp chuyển động với ảnh dáng nên đung đưa theo cô.
 * Toạ độ mảnh lấy từ [FaceMap]; hộp chứa có đúng tỉ lệ ảnh dáng nên toạ độ theo phần trăm luôn khớp.
 */
@Composable
private fun FaceOverlays(pose: MascotPose, mouthLevel: Flow<Float>, modifier: Modifier = Modifier) {
    var blinking by remember { mutableStateOf(false) }
    var mouth by remember { mutableStateOf(MouthShape.CLOSED) }

    LaunchedEffect(pose) {
        blinking = false
        if (!pose.canBlink()) return@LaunchedEffect
        while (true) {
            delay(blinkDelayMs(Random.nextFloat()))
            blinking = true
            delay(BLINK_DURATION_MS)
            blinking = false
        }
    }

    LaunchedEffect(mouthLevel) {
        val smoother = MouthSmoother()
        mouthLevel.collectLatest { level ->
            mouth = mouthShapeFor(smoother.next(level))
            delay(LEVEL_SILENCE_MS)
            smoother.reset()
            mouth = MouthShape.CLOSED
        }
    }

    val mouthAlpha by animateFloatAsState(
        targetValue = if (pose == MascotPose.SPEAK) 1f else 0f,
        animationSpec = tween(220),
        label = "mouth-alpha",
    )

    BoxWithConstraints(modifier = modifier) {
        if (blinking && pose.canBlink()) {
            FacePatch(R.drawable.mascot_blink_left, FaceMap.EYE_LEFT, maxWidth, maxHeight)
            FacePatch(R.drawable.mascot_blink_right, FaceMap.EYE_RIGHT, maxWidth, maxHeight)
        }
        if (mouthAlpha > 0f) {
            FacePatch(mouth.drawable(), FaceMap.MOUTH, maxWidth, maxHeight, Modifier.alpha(mouthAlpha))
        }
    }
}

@Composable
private fun FacePatch(
    @DrawableRes res: Int,
    rect: FaceRect,
    width: Dp,
    height: Dp,
    modifier: Modifier = Modifier,
) {
    Image(
        painter = painterResource(res),
        contentDescription = null,
        modifier = modifier
            .offset(x = width * rect.leftFraction, y = height * rect.topFraction)
            .size(width = width * rect.widthFraction, height = height * rect.heightFraction),
        contentScale = ContentScale.FillBounds,
    )
}

@DrawableRes
private fun MouthShape.drawable(): Int = when (this) {
    MouthShape.CLOSED -> R.drawable.mascot_mouth_closed
    MouthShape.SMALL -> R.drawable.mascot_mouth_small
    MouthShape.OPEN -> R.drawable.mascot_mouth_open
    MouthShape.WIDE -> R.drawable.mascot_mouth_wide
}
```

- [ ] **Step 2: Sửa `VoiceScreen.kt`**

- `VoiceScreen`: gọi `VoiceContent(state = state, onToggle = ..., onAsk = ..., outputLevel = viewModel.outputLevel)`.
- `VoiceContent`: thêm tham số `outputLevel: Flow<Float>` (sau `onAsk`), import `kotlinx.coroutines.flow.Flow`, và truyền `mouthLevel = outputLevel` vào `AvatarStage(...)`.

- [ ] **Step 3: Biên dịch**

Run: `./gradlew.bat testDebugUnitTest assembleRelease`
Expected: BUILD SUCCESSFUL, 159 + 7 = 166 test pass.

- [ ] **Step 4: Commit**

```bash
git add android/app/src
git commit -m "feat(android): chớp mắt và miệng nhép theo giọng bot trên nhân vật

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 5: Sóng âm trong pill trạng thái

**Files:**
- Create: `ui/components/LevelBars.kt`
- Test: `ui/components/LevelBarsTest.kt`
- Modify: `ui/VoiceScreen.kt`

- [ ] **Step 1: Viết test thất bại**

```kotlin
package com.example.vnculturevoicebot.ui.components

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class LevelBarsTest {
    @Test
    fun silenceIsBaseline() {
        assertEquals(List(BAR_COUNT) { BAR_MIN }, barFractions(0f))
    }

    @Test
    fun fullLevelFollowsTheShape() {
        val bars = barFractions(BAR_FULL_LEVEL)
        assertEquals(BAR_COUNT, bars.size)
        bars.forEachIndexed { i, fraction ->
            assertEquals(BAR_MIN + (1f - BAR_MIN) * BAR_SHAPE[i], fraction, 1e-6f)
        }
    }

    @Test
    fun growsWithLevelAndStaysInRange() {
        val quiet = barFractions(0.05f)
        val loud = barFractions(0.2f)
        quiet.indices.forEach { assertTrue(loud[it] > quiet[it]) }
        (loud + quiet).forEach { assertTrue(it in BAR_MIN..1f) }
    }

    @Test
    fun clampsAboveFull() {
        assertEquals(barFractions(BAR_FULL_LEVEL), barFractions(5f))
    }
}
```

- [ ] **Step 2: Chạy, phải thất bại**

Run: `./gradlew.bat testDebugUnitTest --tests "*LevelBarsTest*"`
Expected: FAIL `Unresolved reference: BAR_COUNT`.

- [ ] **Step 3: Tạo `ui/components/LevelBars.kt`**

```kotlin
package com.example.vnculturevoicebot.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.unit.dp
import com.example.vnculturevoicebot.ui.theme.Primary
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.collectLatest

const val BAR_COUNT = 4
const val BAR_MIN = 0.25f

/** Độ lớn giọng (RMS) ứng với cột cao nhất; số đo giọng Live: phân vị 75 là 0,221, phân vị 99 là 0,338. */
const val BAR_FULL_LEVEL = 0.30f

/** Hình dạng tương đối của các cột để sóng không đều nhau. */
val BAR_SHAPE = listOf(0.7f, 1.0f, 0.85f, 0.55f)

/** Chiều cao tương đối (BAR_MIN..1) của từng cột theo độ lớn giọng. */
fun barFractions(level: Float): List<Float> {
    val strength = (level / BAR_FULL_LEVEL).coerceIn(0f, 1f)
    return List(BAR_COUNT) { i -> BAR_MIN + (1f - BAR_MIN) * strength * BAR_SHAPE[i % BAR_SHAPE.size] }
}

/** Bốn cột sóng âm nhảy theo giọng bot; đặt trong pill khi cô đang nói. */
@Composable
fun LevelBars(levels: Flow<Float>, modifier: Modifier = Modifier) {
    var fractions by remember { mutableStateOf(barFractions(0f)) }

    LaunchedEffect(levels) {
        val smoother = MouthSmoother(decay = 0.7f)
        levels.collectLatest { level ->
            fractions = barFractions(smoother.next(level))
            delay(LEVEL_SILENCE_MS)
            smoother.reset()
            fractions = barFractions(0f)
        }
    }

    Row(
        modifier = modifier.height(14.dp),
        horizontalArrangement = Arrangement.spacedBy(2.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        fractions.forEach { fraction ->
            Box(
                modifier = Modifier
                    .width(3.dp)
                    .fillMaxHeight(fraction)
                    .clip(RoundedCornerShape(2.dp))
                    .background(Primary),
            )
        }
    }
}
```

- [ ] **Step 4: Nối vào pill trong `VoiceScreen.kt`**

- Trong `VoiceContent`, đổi lời gọi `StatusPill(text = statusText(state.phase), isError = isError)` thành:

```kotlin
            StatusPill(
                text = statusText(state.phase),
                isError = isError,
                speaking = state.phase == Phase.SPEAKING,
                outputLevel = outputLevel,
            )
```

- Đổi `private fun StatusPill(text: String, isError: Boolean)` thành `private fun StatusPill(text: String, isError: Boolean, speaking: Boolean, outputLevel: Flow<Float>)` và thay khối `Box(modifier = Modifier.size(8.dp).clip(CircleShape).background(...))` (chấm trạng thái) bằng:

```kotlin
            if (speaking) {
                LevelBars(levels = outputLevel)
            } else {
                Box(
                    modifier = Modifier
                        .size(8.dp)
                        .clip(CircleShape)
                        .background(if (isError) Danger else Primary),
                )
            }
```

- Thêm import `com.example.vnculturevoicebot.ui.components.LevelBars`.

- [ ] **Step 5: Chạy toàn bộ test, build và lint**

Run: `./gradlew.bat testDebugUnitTest assembleRelease lintDebug`
Expected: BUILD SUCCESSFUL, 170 test pass (166 + 4), 0 failures, lint 0 error.

- [ ] **Step 6: Commit**

```bash
git add android/app/src
git commit -m "feat(android): sóng âm trong pill trạng thái khi cô đang nói

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 6: Kiểm chứng và chỉnh trên máy (Claude làm cùng người dùng)

Không giao agy.

- [ ] **Step 1: Claude kiểm lại độc lập** — `git log --oneline`, đọc diff từng commit, chạy `./gradlew.bat testDebugUnitTest assembleRelease lintDebug` ở `android`, báo số test thật.
- [ ] **Step 2: Cài APK release lên Poco** (`adb install -r android\app\build\outputs\apk\release\app-release.apk`; nếu máy `offline`/`unauthorized` thì `adb kill-server` rồi chờ `device`). Không cần deploy backend.
- [ ] **Step 3: Người dùng chạy danh sách kiểm:**
  1. Để cô đứng yên (chưa bấm Nói): cô thỉnh thoảng chớp mắt, khoảng 3–5 giây một lần, chớp tự nhiên, không có vệt hay đường viền lạ quanh mắt.
  2. Bấm chip hỏi để cô nói: miệng **nhép theo giọng**, mở to lúc nhấn giọng, khép lúc nghỉ, không đứng yên một hình.
  3. Miệng nhép **đúng lúc** nghe thấy (không lệch rõ so với tiếng).
  4. Trong pill: lúc cô đang nói thấy bốn cột sóng âm nhảy theo giọng; khi hết nói trở lại chấm tròn.
  5. Chuyển dáng (Nói sang Lắng nghe, Chào, Suy nghĩ): chớp mắt vẫn đúng chỗ ở dáng Lắng nghe, Suy nghĩ, Ngại ngùng; dáng Chào và Vui mừng không chớp.
  6. Cô vẫn đung đưa và thở bình thường, máy không giật hay nóng sau 2 phút.
- [ ] **Step 4: Chỉnh theo phản hồi, mỗi lần một commit `fix(android): ...`:**
  - miệng lệch so với tiếng: đổi `AndroidVoiceAudio.OUTPUT_LATENCY_MS` (tăng nếu miệng nhép **sớm** hơn tiếng, giảm nếu **muộn**), bước 40 ms;
  - miệng mở quá nhiều hoặc quá ít: đổi ngưỡng trong `mouthShapeFor` (`FaceMotion.kt`) và sửa `FaceMotionTest.mouthShapeFollowsThresholds` cho khớp;
  - sóng âm quá thấp hoặc quá cao: đổi `BAR_FULL_LEVEL` (`LevelBars.kt`);
  - vệt quanh mắt khi chớp: chỉnh `EYE_LEFT`, `EYE_RIGHT` trong `tools/mascot/make_face_patches.py` và trong `FaceMap`, chạy lại script (`PYTHONPATH=<thư mục Pillow> python tools/mascot/make_face_patches.py`), cập nhật `patchRectsMatchTheAssetSizes`.
- [ ] **Step 5: Cập nhật memory** `voicebot-project.md` (Plan 10 xong, các hằng số đã chốt).

---

## Tự kiểm lại plan so với spec

**Phủ spec (mục 5, chuyển động mức B):** chớp mắt ngẫu nhiên 3–5 giây (Task 3 `blinkDelayMs`, Task 4 lớp mảnh ghép); miệng theo độ lớn giọng bot phát (Task 1–2 đo và phát mức, Task 3 ngưỡng, Task 4 dán mảnh miệng); bảng căn chỉnh mắt/miệng từng dáng (`FaceMap`, một bảng vì mọi dáng cùng toạ độ, đã đo bằng mắt trên ảnh và kiểm bằng ảnh dán thử); sóng âm trong pill "Đang nói" (Task 5). **Lệch có chủ ý:** (1) chế độ debug hiện khung căn chỉnh không làm vì căn chỉnh đã kiểm bằng ảnh dán thử trước khi viết plan; (2) mức mở miệng chỉ áp cho dáng Đang nói (các dáng khác giữ miệng gốc).

**Quét chỗ trống:** không có "TBD/TODO"; mọi bước code có mã đầy đủ.

**Nhất quán kiểu:** `PcmLevel.rms(pcm, offset, length)` (Task 1) dùng trong `LevelTimeline` (Task 1); `LevelTimeline.onChunk/levelAt/reset` (Task 1) dùng trong `AndroidVoiceAudio` (Task 2); `VoiceAudio.outputLevel` (Task 2) khớp `FakeAudio.outputLevel` và `VoiceViewModel.outputLevel`; `MouthShape`, `mouthShapeFor`, `MouthSmoother`, `LEVEL_SILENCE_MS`, `BLINK_DURATION_MS`, `blinkDelayMs`, `canBlink`, `FaceRect`, `FaceMap` (Task 3) dùng ở Task 4–5; tên tài nguyên `mascot_blink_left/right`, `mascot_mouth_closed/small/open/wide` khớp script sinh mảnh; `barFractions`, `BAR_*`, `LevelBars` (Task 5) khớp test; `pcmOf` định nghĩa trong `PcmLevelTest.kt` (internal, cùng package `audio`) và dùng lại trong `LevelTimelineTest`.
