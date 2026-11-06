# Plan 2: Android app voicebot

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** App Android (Kotlin + Compose) cho phép mở một phiên hội thoại giọng nói liên tục với backend ở Plan 1. App có transcript realtime, chip "Đang tra cứu…", ngắt lời (barge-in) và chống tiếng vọng bằng đường âm thanh dành cho cuộc gọi.

**Architecture:**
- `MainActivity` → `VoiceScreen` (Compose) → `VoiceViewModel` (máy trạng thái).
- ViewModel chỉ phụ thuộc hai interface:
  - `VoiceConnector`/`VoiceConnection`: WebSocket, cài đặt bằng OkHttp.
  - `VoiceAudio`: thu và phát âm thanh, cài đặt bằng `AudioRecord`/`AudioTrack` dùng chung một audio session ở chế độ cuộc gọi.
- Nhờ hai interface này, logic được unit test trên JVM bằng fake.

**Tech Stack:** Kotlin 2.0.0, AGP 8.8.0 (Android Studio Ladybug chỉ hỗ trợ tới 8.8), compileSdk 35, minSdk 24, Compose BOM 2024.12.01, OkHttp 4.12.0, kotlinx-serialization-json 1.7.3, coroutines 1.9.0, JUnit 4.

**Spec:** `docs/superpowers/specs/2026-11-30-voicebot-design.md` (mục 4 và mục 5). Backend: Plan 1 (đang chạy bằng `docker-compose.dev.yml`).

**Quy ước:**
- Lệnh chạy trong **Git Bash** từ `E:/Do-an-2026/vn-culture-voicebot/android` trừ khi ghi khác.
- Package gốc: `com.example.vnculturevoicebot`, đường dẫn `app/src/main/java/com/example/vnculturevoicebot/` (viết tắt là `$PKG`).
- Mỗi commit kết thúc bằng dòng `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

---

## Cấu trúc file sau Plan 2

```
android/app/src/
├── main/
│   ├── AndroidManifest.xml                         # + quyền RECORD_AUDIO, INTERNET, MODIFY_AUDIO_SETTINGS
│   └── java/com/example/vnculturevoicebot/
│       ├── MainActivity.kt                         # tạo ViewModel với dependency thật
│       ├── protocol/Protocol.kt                    # ServerEvent, Role, Protocol.parse
│       ├── voice/VoiceConnection.kt                # SocketEvent, VoiceConnection, VoiceConnector
│       ├── voice/OkHttpVoiceConnector.kt
│       ├── audio/VoiceAudio.kt                     # interface
│       ├── audio/AndroidVoiceAudio.kt              # AudioRecord + AudioTrack + AEC + loa ngoài
│       └── ui/
│           ├── VoiceViewModel.kt                   # Phase, ChatMessage, UiState, VoiceViewModel
│           └── VoiceScreen.kt
├── debug/
│   ├── AndroidManifest.xml                         # networkSecurityConfig (cho phép ws:// tới localhost)
│   └── res/xml/network_security_config.xml
└── test/java/com/example/vnculturevoicebot/
    ├── protocol/ProtocolTest.kt
    ├── voice/OkHttpVoiceConnectorTest.kt
    └── ui/{MainDispatcherRule.kt, Fakes.kt, VoiceViewModelTest.kt}
```

---

### Task 1: Sửa lỗi build có sẵn của template, thêm dependency và BuildConfig

Template đang dùng `core-ktx 1.17.0` / `activity-compose 1.11.0`, hai thư viện này đòi compileSdk 36 + AGP ≥ 8.9.1, nên `assembleDebug` fail. Ta hạ thư viện về bản tương thích AGP 8.8 + compileSdk 35 thay vì nâng AGP, vì Android Studio Ladybug chỉ hỗ trợ tới AGP 8.8.

**Files:**
- Modify (ghi đè): `android/gradle/libs.versions.toml`, `android/app/build.gradle.kts`
- Modify: `android/local.properties` (thêm khoá; file này không commit)

- [ ] **Step 1: Ghi đè `android/gradle/libs.versions.toml`**

```toml
[versions]
agp = "8.8.0"
kotlin = "2.0.0"
coreKtx = "1.15.0"
junit = "4.13.2"
junitVersion = "1.2.1"
espressoCore = "3.6.1"
lifecycle = "2.8.7"
activityCompose = "1.10.1"
composeBom = "2024.12.01"
coroutines = "1.9.0"
okhttp = "4.12.0"
serializationJson = "1.7.3"

[libraries]
androidx-core-ktx = { group = "androidx.core", name = "core-ktx", version.ref = "coreKtx" }
junit = { group = "junit", name = "junit", version.ref = "junit" }
androidx-junit = { group = "androidx.test.ext", name = "junit", version.ref = "junitVersion" }
androidx-espresso-core = { group = "androidx.test.espresso", name = "espresso-core", version.ref = "espressoCore" }
androidx-lifecycle-runtime-ktx = { group = "androidx.lifecycle", name = "lifecycle-runtime-ktx", version.ref = "lifecycle" }
androidx-lifecycle-runtime-compose = { group = "androidx.lifecycle", name = "lifecycle-runtime-compose", version.ref = "lifecycle" }
androidx-lifecycle-viewmodel-compose = { group = "androidx.lifecycle", name = "lifecycle-viewmodel-compose", version.ref = "lifecycle" }
androidx-activity-compose = { group = "androidx.activity", name = "activity-compose", version.ref = "activityCompose" }
androidx-compose-bom = { group = "androidx.compose", name = "compose-bom", version.ref = "composeBom" }
androidx-ui = { group = "androidx.compose.ui", name = "ui" }
androidx-ui-graphics = { group = "androidx.compose.ui", name = "ui-graphics" }
androidx-ui-tooling = { group = "androidx.compose.ui", name = "ui-tooling" }
androidx-ui-tooling-preview = { group = "androidx.compose.ui", name = "ui-tooling-preview" }
androidx-ui-test-manifest = { group = "androidx.compose.ui", name = "ui-test-manifest" }
androidx-ui-test-junit4 = { group = "androidx.compose.ui", name = "ui-test-junit4" }
androidx-material3 = { group = "androidx.compose.material3", name = "material3" }
kotlinx-coroutines-android = { group = "org.jetbrains.kotlinx", name = "kotlinx-coroutines-android", version.ref = "coroutines" }
kotlinx-coroutines-test = { group = "org.jetbrains.kotlinx", name = "kotlinx-coroutines-test", version.ref = "coroutines" }
kotlinx-serialization-json = { group = "org.jetbrains.kotlinx", name = "kotlinx-serialization-json", version.ref = "serializationJson" }
okhttp = { group = "com.squareup.okhttp3", name = "okhttp", version.ref = "okhttp" }
okhttp-mockwebserver = { group = "com.squareup.okhttp3", name = "mockwebserver", version.ref = "okhttp" }

[plugins]
android-application = { id = "com.android.application", version.ref = "agp" }
kotlin-android = { id = "org.jetbrains.kotlin.android", version.ref = "kotlin" }
kotlin-compose = { id = "org.jetbrains.kotlin.plugin.compose", version.ref = "kotlin" }
```

- [ ] **Step 2: Ghi đè `android/app/build.gradle.kts`**

```kotlin
import java.util.Properties

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.compose)
}

val localProps = Properties().apply {
    val file = rootProject.file("local.properties")
    if (file.exists()) file.inputStream().use { load(it) }
}

fun localProp(key: String, default: String): String = localProps.getProperty(key) ?: default

android {
    namespace = "com.example.vnculturevoicebot"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.example.vnculturevoicebot"
        minSdk = 24
        targetSdk = 35
        versionCode = 1
        versionName = "1.0"

        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
        buildConfigField("String", "APP_TOKEN", "\"${localProp("app.token", "")}\"")
    }

    buildTypes {
        debug {
            buildConfigField(
                "String", "BACKEND_URL",
                "\"${localProp("backend.url.debug", "ws://127.0.0.1:8000/ws/voice")}\"",
            )
        }
        release {
            isMinifyEnabled = false
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
            )
            // APK demo cho buổi bảo vệ: ký bằng debug key, không phát hành Play Store.
            signingConfig = signingConfigs.getByName("debug")
            buildConfigField(
                "String", "BACKEND_URL",
                "\"${localProp("backend.url.release", "wss://voicebot.sonktx.io.vn/ws/voice")}\"",
            )
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_11
        targetCompatibility = JavaVersion.VERSION_11
    }
    kotlinOptions {
        jvmTarget = "11"
    }
    buildFeatures {
        compose = true
        buildConfig = true
    }
}

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.lifecycle.runtime.ktx)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.activity.compose)
    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.ui)
    implementation(libs.androidx.ui.graphics)
    implementation(libs.androidx.ui.tooling.preview)
    implementation(libs.androidx.material3)
    implementation(libs.kotlinx.coroutines.android)
    implementation(libs.kotlinx.serialization.json)
    implementation(libs.okhttp)

    testImplementation(libs.junit)
    testImplementation(libs.kotlinx.coroutines.test)
    testImplementation(libs.okhttp.mockwebserver)
    androidTestImplementation(libs.androidx.junit)
    androidTestImplementation(libs.androidx.espresso.core)
    androidTestImplementation(platform(libs.androidx.compose.bom))
    androidTestImplementation(libs.androidx.ui.test.junit4)
    debugImplementation(libs.androidx.ui.tooling)
    debugImplementation(libs.androidx.ui.test.manifest)
}
```

- [ ] **Step 3: Thêm `app.token` vào `android/local.properties`** (lấy từ `../.env`, **không in giá trị ra màn hình**)

```bash
grep -q '^app.token=' local.properties || echo "app.token=$(grep '^APP_TOKEN=' ../.env | cut -d= -f2-)" >> local.properties
grep -c '^app.token=.\+' local.properties
```

Expected: in ra `1`.

- [ ] **Step 4: Build**

Run: `./gradlew assembleDebug testDebugUnitTest`
Expected: `BUILD SUCCESSFUL` (ExampleUnitTest của template pass).

- [ ] **Step 5: Commit**

```bash
cd ..
git add android/gradle/libs.versions.toml android/app/build.gradle.kts
git status --short | grep -q "local.properties" && echo "STOP: local.properties staged" || true
git commit -m "fix(android): align deps with AGP 8.8/compileSdk 35, add OkHttp, BuildConfig" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 2: `Protocol.kt`: parse sự kiện từ server

**Files:**
- Create: `$PKG/protocol/Protocol.kt`
- Test: `android/app/src/test/java/com/example/vnculturevoicebot/protocol/ProtocolTest.kt`

- [ ] **Step 1: Viết test**

```kotlin
package com.example.vnculturevoicebot.protocol

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ProtocolTest {
    @Test
    fun parsesBotTranscript() {
        assertEquals(
            ServerEvent.Transcript(Role.BOT, "Xin chào", true),
            Protocol.parse("""{"type":"transcript","role":"bot","text":"Xin chào","final":true}"""),
        )
    }

    @Test
    fun parsesUserTranscriptWithoutFinalAsNotFinal() {
        assertEquals(
            ServerEvent.Transcript(Role.USER, "Bánh chưng", false),
            Protocol.parse("""{"type":"transcript","role":"user","text":"Bánh chưng"}"""),
        )
    }

    @Test
    fun parsesState() {
        assertEquals(ServerEvent.State("searching"), Protocol.parse("""{"type":"state","value":"searching"}"""))
    }

    @Test
    fun parsesInterrupted() {
        assertEquals(ServerEvent.Interrupted, Protocol.parse("""{"type":"interrupted"}"""))
    }

    @Test
    fun parsesError() {
        assertEquals(
            ServerEvent.Error("busy", "Máy chủ đang bận"),
            Protocol.parse("""{"type":"error","code":"busy","message":"Máy chủ đang bận"}"""),
        )
    }

    @Test
    fun unknownOrInvalidInputBecomesUnknown() {
        assertTrue(Protocol.parse("not json") is ServerEvent.Unknown)
        assertTrue(Protocol.parse("[1,2]") is ServerEvent.Unknown)
        assertTrue(Protocol.parse("""{"type":"something_new"}""") is ServerEvent.Unknown)
        assertTrue(Protocol.parse("""{"type":{"nested":1}}""") is ServerEvent.Unknown)
    }
}
```

- [ ] **Step 2: Chạy test để thấy fail**

Run: `./gradlew testDebugUnitTest --tests "*ProtocolTest"`
Expected: FAIL, lỗi compile `Unresolved reference: ServerEvent`.

- [ ] **Step 3: Viết `$PKG/protocol/Protocol.kt`**

```kotlin
package com.example.vnculturevoicebot.protocol

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.booleanOrNull
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonPrimitive

enum class Role { USER, BOT }

/** Sự kiện JSON server gửi xuống (spec mục 5). */
sealed interface ServerEvent {
    data class Transcript(val role: Role, val text: String, val final: Boolean) : ServerEvent
    data class State(val value: String) : ServerEvent
    data object Interrupted : ServerEvent
    data class Error(val code: String, val message: String) : ServerEvent
    data class Unknown(val raw: String) : ServerEvent
}

object Protocol {
    const val STOP_MESSAGE = """{"type":"stop"}"""
    const val CLOSE_UNAUTHORIZED = 4401
    const val CLOSE_BUSY = 4429

    fun parse(raw: String): ServerEvent {
        val obj = runCatching { Json.parseToJsonElement(raw) as? JsonObject }.getOrNull()
            ?: return ServerEvent.Unknown(raw)

        fun str(key: String): String? = runCatching { obj[key]?.jsonPrimitive?.contentOrNull }.getOrNull()
        fun bool(key: String): Boolean? = runCatching { obj[key]?.jsonPrimitive?.booleanOrNull }.getOrNull()

        return when (str("type")) {
            "transcript" -> ServerEvent.Transcript(
                role = if (str("role") == "user") Role.USER else Role.BOT,
                text = str("text").orEmpty(),
                final = bool("final") ?: false,
            )
            "state" -> ServerEvent.State(str("value").orEmpty())
            "interrupted" -> ServerEvent.Interrupted
            "error" -> ServerEvent.Error(str("code").orEmpty(), str("message").orEmpty())
            else -> ServerEvent.Unknown(raw)
        }
    }
}
```

- [ ] **Step 4: Chạy test để thấy pass**

Run: `./gradlew testDebugUnitTest --tests "*ProtocolTest"`
Expected: `BUILD SUCCESSFUL`, 6 test pass.

- [ ] **Step 5: Commit**

```bash
cd ..
git add android/app/src/main/java/com/example/vnculturevoicebot/protocol android/app/src/test/java/com/example/vnculturevoicebot/protocol
git commit -m "feat(android): parse server protocol events" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 3: `VoiceConnection` + `OkHttpVoiceConnector`

**Files:**
- Create: `$PKG/voice/VoiceConnection.kt`, `$PKG/voice/OkHttpVoiceConnector.kt`
- Test: `android/app/src/test/java/com/example/vnculturevoicebot/voice/OkHttpVoiceConnectorTest.kt`

- [ ] **Step 1: Viết `$PKG/voice/VoiceConnection.kt`** (chỉ chứa interface)

```kotlin
package com.example.vnculturevoicebot.voice

import com.example.vnculturevoicebot.protocol.ServerEvent
import kotlinx.coroutines.flow.Flow

sealed interface SocketEvent {
    data object Opened : SocketEvent
    class Audio(val pcm: ByteArray) : SocketEvent
    data class Server(val event: ServerEvent) : SocketEvent
    data class Closed(val code: Int, val reason: String) : SocketEvent
    data class Failure(val message: String) : SocketEvent
}

/** Một phiên WebSocket với backend. `events` kết thúc sau Closed hoặc Failure. */
interface VoiceConnection {
    val events: Flow<SocketEvent>
    fun sendAudio(pcm: ByteArray): Boolean
    fun sendStop()
    fun close()
}

fun interface VoiceConnector {
    fun connect(): VoiceConnection
}
```

- [ ] **Step 2: Viết test**

```kotlin
package com.example.vnculturevoicebot.voice

import com.example.vnculturevoicebot.protocol.Protocol
import com.example.vnculturevoicebot.protocol.ServerEvent
import java.util.concurrent.LinkedBlockingQueue
import java.util.concurrent.TimeUnit
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import okio.ByteString
import okio.ByteString.Companion.toByteString
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class OkHttpVoiceConnectorTest {
    private val server = MockWebServer()

    @After
    fun tearDown() {
        server.shutdown()
    }

    @Test
    fun sendsTokenAndExchangesFrames() = runBlocking {
        val received = LinkedBlockingQueue<Any>()
        server.enqueue(MockResponse().withWebSocketUpgrade(object : WebSocketListener() {
            override fun onOpen(webSocket: WebSocket, response: Response) {
                webSocket.send("""{"type":"state","value":"listening"}""")
                webSocket.send(byteArrayOf(1, 2, 3).toByteString())
            }

            override fun onMessage(webSocket: WebSocket, bytes: ByteString) {
                received.add(bytes.toByteArray().toList())
            }

            override fun onMessage(webSocket: WebSocket, text: String) {
                received.add(text)
                webSocket.close(1000, "bye")
            }
        }))
        server.start()
        val url = server.url("/ws/voice").toString().replaceFirst("http", "ws")

        val connection = OkHttpVoiceConnector(url, "secret").connect()
        val events = mutableListOf<SocketEvent>()
        withTimeout(5_000) {
            connection.events.collect { event ->
                events += event
                if (event is SocketEvent.Opened) {
                    connection.sendAudio(byteArrayOf(9, 8))
                    connection.sendStop()
                }
            }
        }

        assertEquals("Bearer secret", server.takeRequest().getHeader("Authorization"))
        assertEquals(SocketEvent.Opened, events[0])
        assertEquals(SocketEvent.Server(ServerEvent.State("listening")), events[1])
        assertEquals(listOf<Byte>(1, 2, 3), (events[2] as SocketEvent.Audio).pcm.toList())
        assertEquals(SocketEvent.Closed(1000, "bye"), events.last())
        assertEquals(listOf<Byte>(9, 8), received.poll(2, TimeUnit.SECONDS))
        assertEquals(Protocol.STOP_MESSAGE, received.poll(2, TimeUnit.SECONDS))
    }

    @Test
    fun reportsFailureWhenServerUnreachable() = runBlocking {
        server.start()
        val url = server.url("/ws/voice").toString().replaceFirst("http", "ws")
        server.shutdown()

        val events = mutableListOf<SocketEvent>()
        withTimeout(10_000) {
            OkHttpVoiceConnector(url, "secret").connect().events.collect { events += it }
        }

        assertTrue(events.single() is SocketEvent.Failure)
    }
}
```

- [ ] **Step 3: Chạy test để thấy fail**

Run: `./gradlew testDebugUnitTest --tests "*OkHttpVoiceConnectorTest"`
Expected: FAIL, lỗi compile `Unresolved reference: OkHttpVoiceConnector`.

- [ ] **Step 4: Viết `$PKG/voice/OkHttpVoiceConnector.kt`**

```kotlin
package com.example.vnculturevoicebot.voice

import com.example.vnculturevoicebot.protocol.Protocol
import java.util.concurrent.TimeUnit
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.receiveAsFlow
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import okio.ByteString
import okio.ByteString.Companion.toByteString

class OkHttpVoiceConnector(
    private val url: String,
    private val token: String,
    private val client: OkHttpClient = OkHttpClient.Builder()
        .pingInterval(20, TimeUnit.SECONDS)
        .build(),
) : VoiceConnector {

    override fun connect(): VoiceConnection {
        val channel = Channel<SocketEvent>(Channel.UNLIMITED)
        val request = Request.Builder()
            .url(url)
            .header("Authorization", "Bearer $token")
            .build()

        val socket = client.newWebSocket(request, object : WebSocketListener() {
            override fun onOpen(webSocket: WebSocket, response: Response) {
                channel.trySend(SocketEvent.Opened)
            }

            override fun onMessage(webSocket: WebSocket, text: String) {
                channel.trySend(SocketEvent.Server(Protocol.parse(text)))
            }

            override fun onMessage(webSocket: WebSocket, bytes: ByteString) {
                channel.trySend(SocketEvent.Audio(bytes.toByteArray()))
            }

            override fun onClosing(webSocket: WebSocket, code: Int, reason: String) {
                channel.trySend(SocketEvent.Closed(code, reason))
                webSocket.close(1000, null)
                channel.close()
            }

            override fun onClosed(webSocket: WebSocket, code: Int, reason: String) {
                channel.close()
            }

            override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
                channel.trySend(SocketEvent.Failure(t.message ?: t.javaClass.simpleName))
                channel.close()
            }
        })

        return object : VoiceConnection {
            override val events: Flow<SocketEvent> = channel.receiveAsFlow()
            override fun sendAudio(pcm: ByteArray): Boolean = socket.send(pcm.toByteString())
            override fun sendStop() {
                socket.send(Protocol.STOP_MESSAGE)
            }
            override fun close() {
                socket.close(1000, null)
                channel.close()
            }
        }
    }
}
```

- [ ] **Step 5: Chạy test để thấy pass**

Run: `./gradlew testDebugUnitTest --tests "*OkHttpVoiceConnectorTest"`
Expected: `BUILD SUCCESSFUL`, 2 test pass.

- [ ] **Step 6: Commit**

```bash
cd ..
git add android/app/src/main/java/com/example/vnculturevoicebot/voice android/app/src/test/java/com/example/vnculturevoicebot/voice
git commit -m "feat(android): OkHttp WebSocket voice connection" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 4: `VoiceViewModel`: máy trạng thái và transcript

Quy tắc ghép transcript:
- Server gửi transcript theo từng đoạn nhỏ (delta).
- Đoạn mới được nối vào bong bóng cuối nếu cùng `role` và bong bóng đó chưa `final`; nếu không thì tạo bong bóng mới.
- Khi nhận `state: listening` (hết lượt) hoặc `interrupted`, mọi bong bóng được đánh dấu `final`.

**Files:**
- Create: `$PKG/audio/VoiceAudio.kt`, `$PKG/ui/VoiceViewModel.kt`
- Test: `android/app/src/test/java/com/example/vnculturevoicebot/ui/MainDispatcherRule.kt`, `.../ui/Fakes.kt`, `.../ui/VoiceViewModelTest.kt`

- [ ] **Step 1: Viết `$PKG/audio/VoiceAudio.kt`**

```kotlin
package com.example.vnculturevoicebot.audio

import kotlinx.coroutines.flow.Flow

interface VoiceAudio {
    /** Bắt đầu thu micro (và chuẩn bị phát). Flow phát khung PCM 16-bit mono 16 kHz, khoảng 40 ms mỗi khung. */
    fun captureFrames(): Flow<ByteArray>

    /** Đưa PCM 16-bit mono 24 kHz vào hàng đợi phát. */
    fun play(pcm: ByteArray)

    /** Dừng và xoá ngay âm thanh đang chờ phát (khi bị ngắt lời). */
    fun flushPlayback()

    /** Giải phóng micro, loa và trả chế độ âm thanh về bình thường. */
    fun stop()
}
```

- [ ] **Step 2: Viết các file hỗ trợ test**

`android/app/src/test/java/com/example/vnculturevoicebot/ui/MainDispatcherRule.kt`:
```kotlin
package com.example.vnculturevoicebot.ui

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.TestDispatcher
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.setMain
import org.junit.rules.TestWatcher
import org.junit.runner.Description

@OptIn(ExperimentalCoroutinesApi::class)
class MainDispatcherRule(
    private val dispatcher: TestDispatcher = UnconfinedTestDispatcher(),
) : TestWatcher() {
    override fun starting(description: Description) = Dispatchers.setMain(dispatcher)
    override fun finished(description: Description) = Dispatchers.resetMain()
}
```

`android/app/src/test/java/com/example/vnculturevoicebot/ui/Fakes.kt`:
```kotlin
package com.example.vnculturevoicebot.ui

import com.example.vnculturevoicebot.audio.VoiceAudio
import com.example.vnculturevoicebot.voice.SocketEvent
import com.example.vnculturevoicebot.voice.VoiceConnection
import com.example.vnculturevoicebot.voice.VoiceConnector
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.receiveAsFlow

class FakeConnection : VoiceConnection {
    private val channel = Channel<SocketEvent>(Channel.UNLIMITED)
    override val events: Flow<SocketEvent> = channel.receiveAsFlow()
    val sentAudio = mutableListOf<List<Byte>>()
    var stopSent = false
    var closed = false

    fun emit(event: SocketEvent) {
        channel.trySend(event)
    }

    override fun sendAudio(pcm: ByteArray): Boolean {
        sentAudio += pcm.toList()
        return true
    }

    override fun sendStop() {
        stopSent = true
    }

    override fun close() {
        closed = true
        channel.close()
    }
}

class FakeConnector : VoiceConnector {
    val connections = mutableListOf<FakeConnection>()
    val last: FakeConnection get() = connections.last()
    override fun connect(): VoiceConnection = FakeConnection().also { connections += it }
}

class FakeAudio : VoiceAudio {
    var captureStarted = 0
    val played = mutableListOf<List<Byte>>()
    var flushes = 0
    var stops = 0

    override fun captureFrames(): Flow<ByteArray> = flow {
        captureStarted++
        emit(byteArrayOf(1, 2))
        awaitCancellation()
    }

    override fun play(pcm: ByteArray) {
        played += pcm.toList()
    }

    override fun flushPlayback() {
        flushes++
    }

    override fun stop() {
        stops++
    }
}
```

- [ ] **Step 3: Viết test**

`android/app/src/test/java/com/example/vnculturevoicebot/ui/VoiceViewModelTest.kt`:
```kotlin
package com.example.vnculturevoicebot.ui

import com.example.vnculturevoicebot.protocol.Role
import com.example.vnculturevoicebot.protocol.ServerEvent
import com.example.vnculturevoicebot.voice.SocketEvent
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

class VoiceViewModelTest {
    @get:Rule
    val mainRule = MainDispatcherRule()

    private val connector = FakeConnector()
    private val audio = FakeAudio()
    private val vm = VoiceViewModel(connector, audio)

    private fun server(event: ServerEvent) = connector.last.emit(SocketEvent.Server(event))

    private fun startAndOpen() {
        vm.start()
        connector.last.emit(SocketEvent.Opened)
        server(ServerEvent.State("listening"))
    }

    @Test
    fun startConnectsThenStreamsMicAfterOpen() {
        vm.start()
        assertEquals(Phase.CONNECTING, vm.state.value.phase)
        assertEquals(0, audio.captureStarted)

        connector.last.emit(SocketEvent.Opened)
        assertEquals(1, audio.captureStarted)
        assertEquals(listOf(listOf<Byte>(1, 2)), connector.last.sentAudio)

        server(ServerEvent.State("listening"))
        assertEquals(Phase.LISTENING, vm.state.value.phase)
        assertTrue(vm.state.value.sessionActive)
    }

    @Test
    fun transcriptChunksMergeUntilTurnEnds() {
        startAndOpen()
        server(ServerEvent.Transcript(Role.USER, "Bánh chưng", true))
        server(ServerEvent.Transcript(Role.BOT, "Bánh chưng gắn ", false))
        server(ServerEvent.Transcript(Role.BOT, "với Tết.", false))

        val messages = vm.state.value.messages
        assertEquals(2, messages.size)
        assertEquals(Role.USER, messages[0].role)
        assertEquals("Bánh chưng gắn với Tết.", messages[1].text)
        assertFalse(messages[1].final)

        server(ServerEvent.State("listening"))
        assertTrue(vm.state.value.messages.all { it.final })

        server(ServerEvent.Transcript(Role.BOT, "Câu mới", false))
        assertEquals(3, vm.state.value.messages.size)
    }

    @Test
    fun searchingAndSpeakingStates() {
        startAndOpen()
        server(ServerEvent.State("searching"))
        assertEquals(Phase.SEARCHING, vm.state.value.phase)
        server(ServerEvent.State("speaking"))
        assertEquals(Phase.SPEAKING, vm.state.value.phase)
    }

    @Test
    fun audioIsPlayedAndInterruptFlushes() {
        startAndOpen()
        connector.last.emit(SocketEvent.Audio(byteArrayOf(5, 6)))
        assertEquals(listOf(listOf<Byte>(5, 6)), audio.played)

        server(ServerEvent.Transcript(Role.BOT, "Đang nói", false))
        server(ServerEvent.Interrupted)
        assertEquals(1, audio.flushes)
        assertEquals(Phase.LISTENING, vm.state.value.phase)
        assertTrue(vm.state.value.messages.all { it.final })
    }

    @Test
    fun stopSendsStopAndReleasesEverything() {
        startAndOpen()
        vm.stop()
        assertTrue(connector.last.stopSent)
        assertTrue(connector.last.closed)
        assertEquals(1, audio.stops)
        assertEquals(Phase.IDLE, vm.state.value.phase)
        assertFalse(vm.state.value.sessionActive)
    }

    @Test
    fun serverErrorShowsMessageAndTearsDown() {
        startAndOpen()
        server(ServerEvent.Error("busy", "Máy chủ đang bận"))
        assertEquals(Phase.ERROR, vm.state.value.phase)
        assertEquals("Máy chủ đang bận", vm.state.value.error)
        assertTrue(connector.last.closed)
        assertEquals(1, audio.stops)
    }

    @Test
    fun unauthorizedCloseShowsTokenError() {
        vm.start()
        connector.last.emit(SocketEvent.Closed(4401, ""))
        assertEquals(Phase.ERROR, vm.state.value.phase)
        assertEquals(VoiceViewModel.MSG_UNAUTHORIZED, vm.state.value.error)
    }

    @Test
    fun connectionFailureShowsConnectError() {
        vm.start()
        connector.last.emit(SocketEvent.Failure("timeout"))
        assertEquals(VoiceViewModel.MSG_CONNECT_FAILED, vm.state.value.error)
    }

    @Test
    fun toggleAfterErrorStartsNewSession() {
        vm.start()
        connector.last.emit(SocketEvent.Failure("timeout"))
        vm.toggle()
        assertEquals(2, connector.connections.size)
        assertEquals(Phase.CONNECTING, vm.state.value.phase)
        assertNull(vm.state.value.error)
    }
}
```

- [ ] **Step 4: Chạy test để thấy fail**

Run: `./gradlew testDebugUnitTest --tests "*VoiceViewModelTest"`
Expected: FAIL, lỗi compile `Unresolved reference: VoiceViewModel`.

- [ ] **Step 5: Viết `$PKG/ui/VoiceViewModel.kt`**

```kotlin
package com.example.vnculturevoicebot.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.vnculturevoicebot.audio.VoiceAudio
import com.example.vnculturevoicebot.protocol.Protocol
import com.example.vnculturevoicebot.protocol.Role
import com.example.vnculturevoicebot.protocol.ServerEvent
import com.example.vnculturevoicebot.voice.SocketEvent
import com.example.vnculturevoicebot.voice.VoiceConnection
import com.example.vnculturevoicebot.voice.VoiceConnector
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

enum class Phase { IDLE, CONNECTING, LISTENING, SEARCHING, SPEAKING, ERROR }

data class ChatMessage(val id: Long, val role: Role, val text: String, val final: Boolean)

data class UiState(
    val phase: Phase = Phase.IDLE,
    val messages: List<ChatMessage> = emptyList(),
    val error: String? = null,
) {
    val sessionActive: Boolean
        get() = phase == Phase.CONNECTING || phase == Phase.LISTENING ||
            phase == Phase.SEARCHING || phase == Phase.SPEAKING
}

class VoiceViewModel(
    private val connector: VoiceConnector,
    private val audio: VoiceAudio,
) : ViewModel() {

    private val _state = MutableStateFlow(UiState())
    val state: StateFlow<UiState> = _state.asStateFlow()

    private var connection: VoiceConnection? = null
    private var sessionJob: Job? = null
    private var captureJob: Job? = null
    private var nextId = 0L

    fun toggle() {
        if (_state.value.sessionActive) stop() else start()
    }

    fun start() {
        if (_state.value.sessionActive) return
        _state.update { it.copy(phase = Phase.CONNECTING, error = null) }
        val conn = connector.connect().also { connection = it }
        sessionJob = viewModelScope.launch {
            conn.events.collect { handle(it, conn) }
        }
    }

    fun stop() {
        connection?.sendStop()
        teardown()
        _state.update { it.copy(phase = Phase.IDLE, messages = finalized(it.messages)) }
    }

    private fun handle(event: SocketEvent, conn: VoiceConnection) {
        when (event) {
            SocketEvent.Opened -> startCapture(conn)
            is SocketEvent.Audio -> audio.play(event.pcm)
            is SocketEvent.Server -> onServerEvent(event.event)
            is SocketEvent.Closed -> fail(
                when (event.code) {
                    Protocol.CLOSE_UNAUTHORIZED -> MSG_UNAUTHORIZED
                    Protocol.CLOSE_BUSY -> MSG_BUSY
                    else -> MSG_CLOSED
                }
            )
            is SocketEvent.Failure -> fail(MSG_CONNECT_FAILED)
        }
    }

    private fun startCapture(conn: VoiceConnection) {
        captureJob = viewModelScope.launch {
            try {
                audio.captureFrames().collect { conn.sendAudio(it) }
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                fail(e.message ?: MSG_MIC_FAILED)
            }
        }
    }

    private fun onServerEvent(event: ServerEvent) {
        when (event) {
            is ServerEvent.Transcript -> addTranscript(event)
            is ServerEvent.State -> when (event.value) {
                "listening" -> _state.update { it.copy(phase = Phase.LISTENING, messages = finalized(it.messages)) }
                "searching" -> _state.update { it.copy(phase = Phase.SEARCHING) }
                "speaking" -> _state.update { it.copy(phase = Phase.SPEAKING) }
            }
            ServerEvent.Interrupted -> {
                audio.flushPlayback()
                _state.update { it.copy(phase = Phase.LISTENING, messages = finalized(it.messages)) }
            }
            is ServerEvent.Error -> fail(event.message.ifBlank { event.code })
            is ServerEvent.Unknown -> Unit
        }
    }

    private fun addTranscript(event: ServerEvent.Transcript) {
        _state.update { s ->
            val last = s.messages.lastOrNull()
            val messages = if (last != null && last.role == event.role && !last.final) {
                s.messages.dropLast(1) + last.copy(text = last.text + event.text, final = event.final)
            } else {
                s.messages + ChatMessage(nextId++, event.role, event.text, event.final)
            }
            s.copy(messages = messages)
        }
    }

    private fun fail(message: String) {
        teardown()
        _state.update { it.copy(phase = Phase.ERROR, error = message, messages = finalized(it.messages)) }
    }

    private fun teardown() {
        captureJob?.cancel()
        captureJob = null
        audio.stop()
        connection?.close()
        connection = null
        val job = sessionJob
        sessionJob = null
        job?.cancel()
    }

    private fun finalized(messages: List<ChatMessage>) =
        messages.map { if (it.final) it else it.copy(final = true) }

    override fun onCleared() {
        teardown()
    }

    companion object {
        const val MSG_CONNECT_FAILED = "Không kết nối được máy chủ. Kiểm tra mạng rồi thử lại."
        const val MSG_UNAUTHORIZED = "Mã truy cập không hợp lệ (APP_TOKEN)."
        const val MSG_BUSY = "Máy chủ đang bận, vui lòng thử lại sau."
        const val MSG_CLOSED = "Phiên đã kết thúc. Hãy bấm Thử lại."
        const val MSG_MIC_FAILED = "Không mở được micro."
    }
}
```

- [ ] **Step 6: Chạy test để thấy pass**

Run: `./gradlew testDebugUnitTest --tests "*VoiceViewModelTest"`
Expected: `BUILD SUCCESSFUL`, 9 test pass.

- [ ] **Step 7: Commit**

```bash
cd ..
git add android/app/src/main/java/com/example/vnculturevoicebot/audio/VoiceAudio.kt android/app/src/main/java/com/example/vnculturevoicebot/ui/VoiceViewModel.kt android/app/src/test/java/com/example/vnculturevoicebot/ui
git commit -m "feat(android): voice session view model with transcript merging" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 5: `AndroidVoiceAudio`: thu và phát qua đường âm thanh cuộc gọi

Đây là phần chống tiếng vọng (spec 4.2):
- `MODE_IN_COMMUNICATION`.
- Thu bằng `VOICE_COMMUNICATION`.
- `AudioTrack` dùng `USAGE_VOICE_COMMUNICATION` và **cùng audio session** với `AudioRecord`, để AEC có tín hiệu tham chiếu.
- Bật AEC và NoiseSuppressor.
- Ưu tiên tai nghe nếu có, nếu không thì dùng loa ngoài (không phát ra loa thoại ở tai).

Class này gọi API phần cứng nên không có unit test; nó được kiểm thử thủ công ở Task 7.

**Files:**
- Create: `$PKG/audio/AndroidVoiceAudio.kt`

- [ ] **Step 1: Viết `$PKG/audio/AndroidVoiceAudio.kt`**

```kotlin
package com.example.vnculturevoicebot.audio

import android.annotation.SuppressLint
import android.content.Context
import android.media.AudioAttributes
import android.media.AudioDeviceInfo
import android.media.AudioFormat
import android.media.AudioManager
import android.media.AudioRecord
import android.media.AudioTrack
import android.media.MediaRecorder
import android.media.audiofx.AcousticEchoCanceler
import android.media.audiofx.AudioEffect
import android.media.audiofx.NoiseSuppressor
import android.os.Build
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.flowOn
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch

class AndroidVoiceAudio(context: Context) : VoiceAudio {

    private val audioManager = context.getSystemService(AudioManager::class.java)
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private val effects = mutableListOf<AudioEffect>()

    @Volatile private var track: AudioTrack? = null
    @Volatile private var playbackQueue = Channel<ByteArray>(Channel.UNLIMITED)
    private var playbackJob: Job? = null

    // Quyền RECORD_AUDIO được xin ở VoiceScreen trước khi bắt đầu phiên.
    @SuppressLint("MissingPermission")
    override fun captureFrames(): Flow<ByteArray> = flow {
        enterCommunicationMode()
        val minBuffer = AudioRecord.getMinBufferSize(IN_RATE, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT)
        val record = AudioRecord(
            MediaRecorder.AudioSource.VOICE_COMMUNICATION,
            IN_RATE,
            AudioFormat.CHANNEL_IN_MONO,
            AudioFormat.ENCODING_PCM_16BIT,
            maxOf(minBuffer, FRAME_BYTES * 4),
        )
        check(record.state == AudioRecord.STATE_INITIALIZED) { "Không mở được micro" }
        attachEffects(record.audioSessionId)
        startPlayback(record.audioSessionId)
        record.startRecording()
        try {
            val buffer = ByteArray(FRAME_BYTES)
            while (currentCoroutineContext().isActive) {
                val read = record.read(buffer, 0, buffer.size)
                if (read > 0) emit(buffer.copyOf(read))
                else if (read < 0) error("Lỗi đọc micro: $read")
            }
        } finally {
            runCatching { record.stop() }
            record.release()
        }
    }.flowOn(Dispatchers.IO)

    override fun play(pcm: ByteArray) {
        playbackQueue.trySend(pcm)
    }

    override fun flushPlayback() {
        while (playbackQueue.tryReceive().isSuccess) Unit
        track?.let {
            it.pause()
            it.flush()
            it.play()
        }
    }

    override fun stop() {
        playbackQueue.close()
        playbackJob?.cancel()
        playbackJob = null
        track?.let {
            runCatching { it.stop() }
            it.release()
        }
        track = null
        effects.forEach { it.release() }
        effects.clear()
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            audioManager.clearCommunicationDevice()
        } else {
            @Suppress("DEPRECATION")
            audioManager.isSpeakerphoneOn = false
        }
        audioManager.mode = AudioManager.MODE_NORMAL
    }

    private fun enterCommunicationMode() {
        audioManager.mode = AudioManager.MODE_IN_COMMUNICATION
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            val devices = audioManager.availableCommunicationDevices
            val preferred = PREFERRED_OUTPUTS.firstNotNullOfOrNull { type -> devices.firstOrNull { it.type == type } }
            preferred?.let { audioManager.setCommunicationDevice(it) }
        } else {
            @Suppress("DEPRECATION")
            audioManager.isSpeakerphoneOn = !audioManager.isWiredHeadsetOn
        }
    }

    private fun attachEffects(sessionId: Int) {
        if (AcousticEchoCanceler.isAvailable()) {
            AcousticEchoCanceler.create(sessionId)?.let { it.enabled = true; effects += it }
        }
        if (NoiseSuppressor.isAvailable()) {
            NoiseSuppressor.create(sessionId)?.let { it.enabled = true; effects += it }
        }
    }

    private fun startPlayback(sessionId: Int) {
        val minBuffer = AudioTrack.getMinBufferSize(OUT_RATE, AudioFormat.CHANNEL_OUT_MONO, AudioFormat.ENCODING_PCM_16BIT)
        val newTrack = AudioTrack.Builder()
            .setAudioAttributes(
                AudioAttributes.Builder()
                    .setUsage(AudioAttributes.USAGE_VOICE_COMMUNICATION)
                    .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
                    .build()
            )
            .setAudioFormat(
                AudioFormat.Builder()
                    .setSampleRate(OUT_RATE)
                    .setChannelMask(AudioFormat.CHANNEL_OUT_MONO)
                    .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                    .build()
            )
            .setTransferMode(AudioTrack.MODE_STREAM)
            .setBufferSizeInBytes(minBuffer * 2)
            .setSessionId(sessionId) // cùng session với AudioRecord → AEC có tín hiệu tham chiếu
            .build()
        newTrack.play()
        track = newTrack
        val queue = Channel<ByteArray>(Channel.UNLIMITED)
        playbackQueue = queue
        playbackJob = scope.launch {
            for (chunk in queue) newTrack.write(chunk, 0, chunk.size)
        }
    }

    private companion object {
        const val IN_RATE = 16_000
        const val OUT_RATE = 24_000
        const val FRAME_BYTES = 1_280 // 40 ms × 16 kHz × 2 byte
        val PREFERRED_OUTPUTS = listOf(
            AudioDeviceInfo.TYPE_WIRED_HEADSET,
            AudioDeviceInfo.TYPE_USB_HEADSET,
            AudioDeviceInfo.TYPE_BLUETOOTH_SCO,
            AudioDeviceInfo.TYPE_BUILTIN_SPEAKER,
        )
    }
}
```

- [ ] **Step 2: Kiểm tra compile**

Run: `./gradlew compileDebugKotlin`
Expected: `BUILD SUCCESSFUL` (có thể có warning về API deprecated, không có error).

- [ ] **Step 3: Commit**

```bash
cd ..
git add android/app/src/main/java/com/example/vnculturevoicebot/audio/AndroidVoiceAudio.kt
git commit -m "feat(android): call-mode audio capture/playback with shared AEC session" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 6: UI, `MainActivity`, manifest và network config cho debug

**Files:**
- Create: `$PKG/ui/VoiceScreen.kt`, `android/app/src/debug/AndroidManifest.xml`, `android/app/src/debug/res/xml/network_security_config.xml`
- Modify (ghi đè): `$PKG/MainActivity.kt`, `android/app/src/main/AndroidManifest.xml`

- [ ] **Step 1: Viết `$PKG/ui/VoiceScreen.kt`**

```kotlin
package com.example.vnculturevoicebot.ui

import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CenterAlignedTopAppBar
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.example.vnculturevoicebot.protocol.Role

@Composable
fun VoiceScreen(viewModel: VoiceViewModel) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val context = LocalContext.current
    val permissionLauncher = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        if (granted) viewModel.start()
    }
    VoiceContent(state = state, onToggle = {
        val granted = ContextCompat.checkSelfPermission(context, Manifest.permission.RECORD_AUDIO) ==
            PackageManager.PERMISSION_GRANTED
        if (state.sessionActive || granted) viewModel.toggle()
        else permissionLauncher.launch(Manifest.permission.RECORD_AUDIO)
    })
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun VoiceContent(state: UiState, onToggle: () -> Unit) {
    Scaffold(topBar = { CenterAlignedTopAppBar(title = { Text("Hướng dẫn viên Văn hoá Việt") }) }) { padding ->
        Column(
            Modifier
                .fillMaxSize()
                .padding(padding)
                .padding(horizontal = 16.dp)
        ) {
            val listState = rememberLazyListState()
            LaunchedEffect(state.messages.size, state.messages.lastOrNull()?.text) {
                if (state.messages.isNotEmpty()) listState.animateScrollToItem(state.messages.lastIndex)
            }
            LazyColumn(
                state = listState,
                modifier = Modifier.weight(1f).fillMaxWidth(),
                verticalArrangement = Arrangement.spacedBy(8.dp),
                contentPadding = PaddingValues(vertical = 12.dp),
            ) {
                items(state.messages, key = { it.id }) { MessageBubble(it) }
            }
            if (state.phase == Phase.SEARCHING) {
                AssistChip(
                    onClick = {},
                    label = { Text("Đang tra cứu…") },
                    modifier = Modifier.align(Alignment.CenterHorizontally),
                )
            }
            state.error?.let {
                Text(
                    it,
                    color = MaterialTheme.colorScheme.error,
                    textAlign = TextAlign.Center,
                    modifier = Modifier.align(Alignment.CenterHorizontally).padding(8.dp),
                )
            }
            Text(
                statusText(state.phase),
                style = MaterialTheme.typography.bodyMedium,
                modifier = Modifier.align(Alignment.CenterHorizontally).padding(8.dp),
            )
            Button(
                onClick = onToggle,
                shape = CircleShape,
                colors = if (state.sessionActive) {
                    ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.error)
                } else {
                    ButtonDefaults.buttonColors()
                },
                modifier = Modifier
                    .align(Alignment.CenterHorizontally)
                    .padding(bottom = 24.dp)
                    .size(96.dp),
            ) {
                Text(
                    when {
                        state.sessionActive -> "Dừng"
                        state.phase == Phase.ERROR -> "Thử lại"
                        else -> "Nói"
                    }
                )
            }
        }
    }
}

fun statusText(phase: Phase): String = when (phase) {
    Phase.IDLE -> "Bấm Nói để bắt đầu trò chuyện"
    Phase.CONNECTING -> "Đang kết nối…"
    Phase.LISTENING -> "Đang nghe…"
    Phase.SEARCHING -> "Đang tra cứu kiến thức…"
    Phase.SPEAKING -> "Đang trả lời…"
    Phase.ERROR -> "Đã xảy ra lỗi"
}

@Composable
private fun MessageBubble(message: ChatMessage) {
    val isUser = message.role == Role.USER
    Row(Modifier.fillMaxWidth(), horizontalArrangement = if (isUser) Arrangement.End else Arrangement.Start) {
        Surface(
            color = if (isUser) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.surfaceVariant,
            shape = RoundedCornerShape(16.dp),
            modifier = Modifier.widthIn(max = 300.dp),
        ) {
            Text(message.text.trim(), modifier = Modifier.padding(horizontal = 14.dp, vertical = 10.dp))
        }
    }
}
```

- [ ] **Step 2: Ghi đè `$PKG/MainActivity.kt`**

```kotlin
package com.example.vnculturevoicebot

import android.os.Bundle
import android.view.WindowManager
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import com.example.vnculturevoicebot.audio.AndroidVoiceAudio
import com.example.vnculturevoicebot.ui.VoiceScreen
import com.example.vnculturevoicebot.ui.VoiceViewModel
import com.example.vnculturevoicebot.ui.theme.VNCultureVoicebotTheme
import com.example.vnculturevoicebot.voice.OkHttpVoiceConnector

class MainActivity : ComponentActivity() {

    private val viewModel: VoiceViewModel by viewModels {
        viewModelFactory {
            initializer {
                VoiceViewModel(
                    connector = OkHttpVoiceConnector(BuildConfig.BACKEND_URL, BuildConfig.APP_TOKEN),
                    audio = AndroidVoiceAudio(applicationContext),
                )
            }
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        setContent {
            VNCultureVoicebotTheme {
                VoiceScreen(viewModel)
            }
        }
    }
}
```

- [ ] **Step 3: Ghi đè `android/app/src/main/AndroidManifest.xml`**

```xml
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:tools="http://schemas.android.com/tools">

    <uses-permission android:name="android.permission.INTERNET" />
    <uses-permission android:name="android.permission.RECORD_AUDIO" />
    <uses-permission android:name="android.permission.MODIFY_AUDIO_SETTINGS" />

    <application
        android:allowBackup="true"
        android:dataExtractionRules="@xml/data_extraction_rules"
        android:fullBackupContent="@xml/backup_rules"
        android:icon="@mipmap/ic_launcher"
        android:label="@string/app_name"
        android:roundIcon="@mipmap/ic_launcher_round"
        android:supportsRtl="true"
        android:theme="@style/Theme.VNCultureVoicebot"
        tools:targetApi="31">
        <activity
            android:name=".MainActivity"
            android:exported="true"
            android:label="@string/app_name"
            android:theme="@style/Theme.VNCultureVoicebot">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />

                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>
    </application>

</manifest>
```

- [ ] **Step 4: Tạo `android/app/src/debug/AndroidManifest.xml`** (chỉ bản debug được dùng `ws://` không mã hoá tới máy local)

```xml
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <application android:networkSecurityConfig="@xml/network_security_config" />
</manifest>
```

- [ ] **Step 5: Tạo `android/app/src/debug/res/xml/network_security_config.xml`**

```xml
<?xml version="1.0" encoding="utf-8"?>
<network-security-config>
    <domain-config cleartextTrafficPermitted="true">
        <domain includeSubdomains="false">127.0.0.1</domain>
        <domain includeSubdomains="false">localhost</domain>
        <domain includeSubdomains="false">10.0.2.2</domain>
    </domain-config>
</network-security-config>
```

- [ ] **Step 6: Build và chạy toàn bộ unit test**

Run: `./gradlew assembleDebug testDebugUnitTest`
Expected: `BUILD SUCCESSFUL`. Unit test gồm Example 1 + Protocol 6 + Connector 2 + ViewModel 9 = 18 test pass. Tổng kết test nằm ở `app/build/reports/tests/testDebugUnitTest/index.html`.

- [ ] **Step 7: Commit**

```bash
cd ..
git add android/app/src/main android/app/src/debug
git commit -m "feat(android): voice screen, activity wiring, permissions, debug cleartext config" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 7: Chạy trên điện thoại thật (người dùng thao tác)

Backend Plan 1 phải đang chạy: `docker compose -f docker-compose.dev.yml up -d` ở gốc repo.

- [ ] **Step 1: Kết nối điện thoại**
  - Bật Developer options và USB debugging trên điện thoại, cắm cáp USB, chấp nhận hộp thoại "Allow USB debugging".
  - Chạy `"$LOCALAPPDATA/Android/Sdk/platform-tools/adb.exe" devices`. Expected: có một dòng `<serial>	device`.

- [ ] **Step 2: Chuyển cổng 8000 của máy tính sang điện thoại** (nhờ đó `ws://127.0.0.1:8000` trên điện thoại trỏ tới backend local)

```bash
"$LOCALAPPDATA/Android/Sdk/platform-tools/adb.exe" reverse tcp:8000 tcp:8000
```

- [ ] **Step 3: Cài và mở app**

```bash
./gradlew installDebug
"$LOCALAPPDATA/Android/Sdk/platform-tools/adb.exe" shell am start -n com.example.vnculturevoicebot/.MainActivity
```

- [ ] **Step 4: Checklist demo thủ công** (dùng **loa ngoài**, không đeo tai nghe)

| Thao tác | Kỳ vọng |
|---|---|
| Bấm "Nói" lần đầu | Hộp thoại xin quyền micro. Cho phép thì trạng thái chuyển "Đang kết nối…" rồi "Đang nghe…" |
| "Xin chào" | Có bong bóng của người dùng (bên phải) và của bot (bên trái), bot nói bằng **loa ngoài** |
| "Bánh chưng thường làm vào dịp nào?" | Có chip "Đang tra cứu…", rồi bot trả lời về Tết |
| "Thế còn bánh tét?" (câu nối tiếp) | Bot hiểu ngữ cảnh và trả lời đúng |
| Để bot nói hết một câu dài, **không** nói gì | Bot **không** tự ngắt lời mình (AEC hoạt động) |
| Nói chen vào khi bot đang nói | Bot dừng ngay và nghe câu mới |
| Bấm "Dừng" | Trạng thái "Bấm Nói để bắt đầu…", micro tắt |
| Tắt Docker backend rồi bấm "Nói" | Hiện "Không kết nối được máy chủ…" và nút "Thử lại" |

- [ ] **Step 5: Kiểm tra log backend** (ở gốc repo)

```bash
docker compose -f docker-compose.dev.yml logs backend --no-log-prefix | grep -E '"event": "(tool_call|session_end)"' | tail -5
```

Expected: có `tool_call` cho các câu hỏi văn hoá, và `session_end` với `reason: app_stop` khi bấm "Dừng".

Nếu bot vẫn tự ngắt lời khi dùng loa ngoài, ghi lại **model điện thoại và phiên bản Android** để xử lý ở plan sau (ví dụ chỉnh `silence_duration_ms` hoặc AEC phần mềm).

---

## Kết thúc Plan 2

App chạy được trên điện thoại thật với backend local. Bước tiếp theo là **Plan 3**: deploy backend lên EC2 (`wss://voicebot.sonktx.io.vn`), build APK release, đánh giá truy hồi và độ trễ cho báo cáo, đồng thời sửa chỉ số `first_audio` (dùng tín hiệu VAD của Gemini).
