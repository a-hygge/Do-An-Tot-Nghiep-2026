# Plan 4: Tài khoản (G1), phần Android

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** App Android có đăng nhập bắt buộc: màn hình đăng nhập, đăng ký, nhập OTP, quên mật khẩu, nút "Đăng nhập với Google", lưu refresh token mã hoá bằng Android Keystore, tự làm mới access token, và phiên nói chuyện dùng JWT thay cho `APP_TOKEN`.

**Architecture:** `AuthApi` (OkHttp + kotlinx-serialization) → `SessionManager` (giữ access token trong bộ nhớ, làm mới có khoá, phát `AuthState`) → `AuthRepository` → các ViewModel (Login / Register / Otp / Forgot). `AppRoot` chọn nhóm màn hình theo `AuthState`. `VoiceViewModel` nhận `AccessTokenProvider` (chính là `SessionManager`) để lấy token trước khi mở WebSocket và tự làm mới khi bị đóng với mã `4401`. Logic nằm sau interface nên unit test chạy trên JVM bằng fake.

**Tech Stack:** Kotlin 2.0.0, AGP 8.8.0, compileSdk 35, Compose BOM 2024.12.01, navigation-compose 2.8.5, androidx.credentials 1.3.0 (+ play-services-auth), googleid 1.1.1, kotlinx-serialization (cần plugin), OkHttp 4.12.0, JUnit 4 + MockWebServer.

**Spec:** `docs/superpowers/specs/2026-12-01-accounts-memory-design.md` (mục 4, 6, 8, 9.2). Backend: Plan 3 (đang chạy ở `http://localhost:8000`, `MAILER=console` nên OTP nằm trong log backend).

**Không gồm:** màn hình Lịch sử (G2), ghi nhớ (G3), thử Google và Resend với dịch vụ thật (cần việc bên ngoài của người dùng, xem cuối plan).

**Quy ước:**
- Lệnh chạy trong **Git Bash** từ `E:/Do-an-2026/vn-culture-voicebot/android` trừ khi ghi khác.
- `$PKG` = `app/src/main/java/com/example/vnculturevoicebot`, `$TEST` = `app/src/test/java/com/example/vnculturevoicebot`. Package gốc `com.example.vnculturevoicebot`.
- Test JVM dùng `runBlocking<Unit> { ... }`. Mỗi commit kết thúc bằng `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`.
- Không in, ghi log hay commit `android/local.properties`.

---

## Cấu trúc file sau Plan 4

```
$PKG/
├── Config.kt                          # voiceSocketUrl()
├── VoicebotApp.kt                     # Application, giữ AppContainer
├── AppContainer.kt                    # tạo và giữ các singleton
├── MainActivity.kt                    # setContent { AppRoot }
├── auth/
│   ├── AuthModels.kt                  # DTO, ApiException, AuthMessages, mã lỗi
│   ├── Validation.kt
│   ├── AuthApi.kt                     # interface + HttpAuthApi
│   ├── TokenStore.kt                  # interface
│   ├── KeystoreTokenStore.kt          # AES-GCM trong Android Keystore
│   ├── SessionManager.kt              # AuthState, AccessTokenProvider, SessionManager
│   ├── AuthRepository.kt              # interface + DefaultAuthRepository, OtpPurpose
│   └── GoogleSignIn.kt                # interface + AndroidGoogleSignIn
├── voice/{VoiceConnection.kt, OkHttpVoiceConnector.kt}   # connect(token)
└── ui/
    ├── VoiceViewModel.kt, VoiceScreen.kt                 # sửa
    ├── AppRoot.kt, HomeScreen.kt, ContextExt.kt
    └── auth/
        ├── FormViewModel.kt, LoginViewModel.kt, RegisterViewModel.kt, OtpViewModel.kt, ForgotViewModel.kt
        ├── AuthComponents.kt, LoginScreen.kt, RegisterScreen.kt, OtpScreen.kt, ForgotScreen.kt, SplashScreen.kt
        └── AuthNavHost.kt
```

---

### Task 1: Dependency, plugin serialization và BuildConfig mới

**Files:**
- Modify: `android/gradle/libs.versions.toml`, `android/app/build.gradle.kts`

(Các thư viện dưới đây đã được thử build trên bản sao của project với AGP 8.8.0 và compileSdk 35.)

- [ ] **Step 1: Sửa `android/gradle/libs.versions.toml`.** Thêm 3 dòng vào cuối khối `[versions]`:

```toml
navigation = "2.8.5"
credentials = "1.3.0"
googleid = "1.1.1"
```

Thêm 4 dòng vào cuối khối `[libraries]`:

```toml
androidx-navigation-compose = { group = "androidx.navigation", name = "navigation-compose", version.ref = "navigation" }
androidx-credentials = { group = "androidx.credentials", name = "credentials", version.ref = "credentials" }
androidx-credentials-play = { group = "androidx.credentials", name = "credentials-play-services-auth", version.ref = "credentials" }
google-googleid = { group = "com.google.android.libraries.identity.googleid", name = "googleid", version.ref = "googleid" }
```

Thêm 1 dòng vào cuối khối `[plugins]`:

```toml
kotlin-serialization = { id = "org.jetbrains.kotlin.plugin.serialization", version.ref = "kotlin" }
```

- [ ] **Step 2: Sửa `android/app/build.gradle.kts`.**
  - Trong khối `plugins { ... }` thêm dòng `alias(libs.plugins.kotlin.serialization)` ngay sau `alias(libs.plugins.kotlin.compose)`.
  - Trong `defaultConfig { ... }`, ngay dưới dòng `buildConfigField("String", "APP_TOKEN", ...)`, thêm:

```kotlin
        buildConfigField("String", "GOOGLE_WEB_CLIENT_ID", "\"${localProp("google.web.client.id", "")}\"")
```

  - Trong `buildTypes { debug { ... } }`, ngay dưới khối `buildConfigField("String", "BACKEND_URL", ...)` của debug, thêm:

```kotlin
            buildConfigField(
                "String", "API_BASE_URL",
                "\"${localProp("api.base.url.debug", "http://127.0.0.1:8000")}\"",
            )
```

  - Trong `buildTypes { release { ... } }`, ngay dưới khối `buildConfigField("String", "BACKEND_URL", ...)` của release, thêm:

```kotlin
            buildConfigField(
                "String", "API_BASE_URL",
                "\"${localProp("api.base.url.release", "https://voicebot.sonktx.io.vn")}\"",
            )
```

  - Trong `dependencies { ... }`, ngay dưới `implementation(libs.okhttp)`, thêm:

```kotlin
    implementation(libs.androidx.navigation.compose)
    implementation(libs.androidx.credentials)
    implementation(libs.androidx.credentials.play)
    implementation(libs.google.googleid)
```

(Giữ nguyên `APP_TOKEN` và `BACKEND_URL` cho tới Task 10, khi `MainActivity` được viết lại.)

- [ ] **Step 3: Build**

Run: `./gradlew assembleDebug testDebugUnitTest`
Expected: `BUILD SUCCESSFUL`. Nếu thất bại ở bước kiểm tra AAR metadata (yêu cầu compileSdk 36 hoặc AGP mới hơn), **dừng và báo** nguyên văn lỗi, không tự nâng AGP hay compileSdk.

- [ ] **Step 4: Commit**

```bash
cd ..
git add android/gradle/libs.versions.toml android/app/build.gradle.kts
git status --short | grep -q "local.properties" && echo "STOP: local.properties staged" || true
git commit -m "build(android): navigation, credentials, googleid, serialization plugin, new BuildConfig fields" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 2: `Config.kt`, thông điệp lỗi, `Validation`

**Files:**
- Create: `$PKG/Config.kt`, `$PKG/auth/AuthModels.kt`, `$PKG/auth/Validation.kt`
- Test: `$TEST/ConfigTest.kt`, `$TEST/auth/ValidationTest.kt`

- [ ] **Step 1: Viết test**

`$TEST/ConfigTest.kt`:
```kotlin
package com.example.vnculturevoicebot

import org.junit.Assert.assertEquals
import org.junit.Test

class ConfigTest {
    @Test
    fun httpBecomesWs() {
        assertEquals("ws://127.0.0.1:8000/ws/voice", voiceSocketUrl("http://127.0.0.1:8000"))
    }

    @Test
    fun httpsBecomesWssAndTrailingSlashIsIgnored() {
        assertEquals("wss://voicebot.sonktx.io.vn/ws/voice", voiceSocketUrl("https://voicebot.sonktx.io.vn/"))
    }
}
```

`$TEST/auth/ValidationTest.kt`:
```kotlin
package com.example.vnculturevoicebot.auth

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ValidationTest {
    @Test
    fun emailValidation() {
        assertTrue(Validation.isValidEmail("lan@example.com"))
        assertTrue(Validation.isValidEmail("  lan.nguyen+tag@mail.example.vn "))
        assertFalse(Validation.isValidEmail(""))
        assertFalse(Validation.isValidEmail("lan"))
        assertFalse(Validation.isValidEmail("lan@"))
        assertFalse(Validation.isValidEmail("lan@example"))
        assertFalse(Validation.isValidEmail("la n@example.com"))
    }

    @Test
    fun passwordValidation() {
        assertTrue(Validation.isValidPassword("12345678"))
        assertFalse(Validation.isValidPassword("1234567"))
    }

    @Test
    fun nameValidation() {
        assertTrue(Validation.isValidName("Lan"))
        assertTrue(Validation.isValidName("x".repeat(60)))
        assertFalse(Validation.isValidName("   "))
        assertFalse(Validation.isValidName("x".repeat(61)))
    }
}
```

- [ ] **Step 2: Chạy test để thấy fail**

Run: `./gradlew testDebugUnitTest --tests "*ConfigTest" --tests "*ValidationTest"`
Expected: FAIL, lỗi compile `Unresolved reference`.

- [ ] **Step 3: Viết code**

`$PKG/Config.kt`:
```kotlin
package com.example.vnculturevoicebot

/** http://host:port → ws://host:port/ws/voice, https://… → wss://… */
fun voiceSocketUrl(apiBaseUrl: String): String =
    apiBaseUrl.trimEnd('/').replaceFirst("http", "ws") + "/ws/voice"
```

`$PKG/auth/AuthModels.kt`:
```kotlin
package com.example.vnculturevoicebot.auth

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class UserDto(
    val id: String,
    val email: String,
    @SerialName("display_name") val displayName: String,
)

@Serializable
data class TokenResponse(
    @SerialName("access_token") val accessToken: String,
    @SerialName("refresh_token") val refreshToken: String,
    @SerialName("expires_in") val expiresIn: Long,
    val user: UserDto,
)

@Serializable
internal data class ErrorEnvelope(val error: ErrorBody)

@Serializable
internal data class ErrorBody(
    val code: String = "",
    val message: String = "",
    @SerialName("retry_after") val retryAfter: Int? = null,
)

/** Lỗi từ API (code theo spec mục 8) hoặc lỗi mạng cục bộ (code = CODE_NETWORK). */
class ApiException(
    val code: String,
    message: String,
    val status: Int = 0,
    val retryAfter: Int? = null,
) : Exception(message)

const val CODE_NETWORK = "network"
const val CODE_BAD_RESPONSE = "bad_response"
const val CODE_INVALID_TOKEN = "invalid_token"
const val CODE_EMAIL_NOT_VERIFIED = "email_not_verified"
const val CODE_RATE_LIMITED = "rate_limited"
const val CODE_MAIL_SEND_FAILED = "mail_send_failed"

object AuthMessages {
    const val NETWORK = "Không kết nối được máy chủ. Kiểm tra mạng rồi thử lại."
    const val GENERIC = "Có lỗi xảy ra. Vui lòng thử lại."
    const val SESSION_EXPIRED = "Phiên đăng nhập đã hết hạn. Hãy đăng nhập lại."
    const val EMAIL_INVALID = "Email không hợp lệ."
    const val PASSWORD_REQUIRED = "Hãy nhập mật khẩu."
    const val PASSWORD_SHORT = "Mật khẩu phải có ít nhất 8 ký tự."
    const val NAME_INVALID = "Tên hiển thị không được để trống và tối đa 60 ký tự."
    const val CODE_INCOMPLETE = "Hãy nhập đủ 6 số."
    const val RESENT = "Đã gửi lại mã xác nhận."
}
```

`$PKG/auth/Validation.kt`:
```kotlin
package com.example.vnculturevoicebot.auth

object Validation {
    const val MIN_PASSWORD_LENGTH = 8
    const val MAX_NAME_LENGTH = 60
    const val OTP_LENGTH = 6

    private val EMAIL = Regex("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$")

    fun isValidEmail(email: String): Boolean = EMAIL.matches(email.trim())

    fun isValidPassword(password: String): Boolean = password.length >= MIN_PASSWORD_LENGTH

    fun isValidName(name: String): Boolean = name.trim().length in 1..MAX_NAME_LENGTH
}
```

- [ ] **Step 4: Chạy test để thấy pass**

Run: `./gradlew testDebugUnitTest --tests "*ConfigTest" --tests "*ValidationTest"`
Expected: `BUILD SUCCESSFUL`.

- [ ] **Step 5: Commit**

```bash
cd ..
git add android/app/src/main/java/com/example/vnculturevoicebot/Config.kt android/app/src/main/java/com/example/vnculturevoicebot/auth android/app/src/test/java/com/example/vnculturevoicebot/ConfigTest.kt android/app/src/test/java/com/example/vnculturevoicebot/auth
git commit -m "feat(android): socket url helper, auth models, input validation" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 3: `AuthApi` (OkHttp)

**Files:**
- Create: `$PKG/auth/AuthApi.kt`, `$TEST/auth/TestUtil.kt`
- Test: `$TEST/auth/HttpAuthApiTest.kt`

- [ ] **Step 1: Viết test**

`$TEST/auth/TestUtil.kt`:
```kotlin
package com.example.vnculturevoicebot.auth

/** Chạy block và trả về ApiException mà nó ném ra (thất bại nếu không có). */
suspend fun apiFailure(block: suspend () -> Unit): ApiException {
    try {
        block()
    } catch (e: ApiException) {
        return e
    }
    throw AssertionError("Expected ApiException")
}
```

`$TEST/auth/HttpAuthApiTest.kt`:
```kotlin
package com.example.vnculturevoicebot.auth

import kotlinx.coroutines.runBlocking
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

private const val TOKENS_JSON =
    """{"access_token":"a1","refresh_token":"r1","expires_in":900,"user":{"id":"u1","email":"lan@example.com","display_name":"Lan"}}"""

class HttpAuthApiTest {
    private val server = MockWebServer()

    @After
    fun tearDown() {
        runCatching { server.shutdown() }
    }

    private fun api(): HttpAuthApi {
        server.start()
        return HttpAuthApi(server.url("/").toString())
    }

    @Test
    fun loginParsesTokensAndSendsJson() = runBlocking<Unit> {
        server.enqueue(MockResponse().setResponseCode(200).setBody(TOKENS_JSON))

        val result = api().login("lan@example.com", "mat-khau-1")

        assertEquals(TokenResponse("a1", "r1", 900, UserDto("u1", "lan@example.com", "Lan")), result)
        val request = server.takeRequest()
        assertEquals("POST", request.method)
        assertEquals("/auth/login", request.path)
        assertTrue(request.getHeader("Content-Type")!!.startsWith("application/json"))
        val body = request.body.readUtf8()
        assertTrue(body.contains("\"email\":\"lan@example.com\""))
        assertTrue(body.contains("\"password\":\"mat-khau-1\""))
    }

    @Test
    fun registerSendsDisplayName() = runBlocking<Unit> {
        server.enqueue(MockResponse().setResponseCode(201).setBody("""{"status":"verification_required"}"""))

        api().register("lan@example.com", "mat-khau-1", "Lan")

        val request = server.takeRequest()
        assertEquals("/auth/register", request.path)
        assertTrue(request.body.readUtf8().contains("\"display_name\":\"Lan\""))
    }

    @Test
    fun noContentEndpointsSucceed() = runBlocking<Unit> {
        repeat(4) { server.enqueue(MockResponse().setResponseCode(204)) }
        val api = api()

        api.resendOtp("lan@example.com", "verify_email")
        api.logout("r1")
        api.forgotPassword("lan@example.com")
        api.resetPassword("lan@example.com", "123456", "mat-khau-moi")

        assertEquals(
            listOf("/auth/resend-otp", "/auth/logout", "/auth/forgot-password", "/auth/reset-password"),
            List(4) { server.takeRequest().path },
        )
    }

    @Test
    fun otherTokenEndpointsParseTokens() = runBlocking<Unit> {
        repeat(3) { server.enqueue(MockResponse().setResponseCode(200).setBody(TOKENS_JSON)) }
        val api = api()

        assertEquals("a1", api.verifyEmail("lan@example.com", "123456").accessToken)
        assertEquals("a1", api.refresh("r0").accessToken)
        assertEquals("a1", api.google("id-token").accessToken)

        assertEquals(listOf("/auth/verify-email", "/auth/refresh", "/auth/google"), List(3) { server.takeRequest().path })
    }

    @Test
    fun errorBodyIsMappedToApiException() = runBlocking<Unit> {
        server.enqueue(
            MockResponse().setResponseCode(409)
                .setBody("""{"error":{"code":"email_taken","message":"Email này đã được đăng ký."}}"""),
        )

        val error = apiFailure { api().register("lan@example.com", "mat-khau-1", "Lan") }

        assertEquals("email_taken", error.code)
        assertEquals(409, error.status)
        assertEquals("Email này đã được đăng ký.", error.message)
        assertNull(error.retryAfter)
    }

    @Test
    fun retryAfterIsReadFromBodyOrHeader() = runBlocking<Unit> {
        server.enqueue(
            MockResponse().setResponseCode(429)
                .setBody("""{"error":{"code":"rate_limited","message":"Chậm lại","retry_after":42}}"""),
        )
        server.enqueue(
            MockResponse().setResponseCode(429).setHeader("Retry-After", "17")
                .setBody("""{"error":{"code":"rate_limited","message":"Chậm lại"}}"""),
        )
        val api = api()

        assertEquals(42, apiFailure { api.resendOtp("a@example.com", "verify_email") }.retryAfter)
        assertEquals(17, apiFailure { api.resendOtp("a@example.com", "verify_email") }.retryAfter)
    }

    @Test
    fun nonJsonErrorBecomesGenericHttpError() = runBlocking<Unit> {
        server.enqueue(MockResponse().setResponseCode(502).setBody("<html>Bad gateway</html>"))

        val error = apiFailure { api().login("lan@example.com", "x") }

        assertEquals("http_502", error.code)
        assertEquals(AuthMessages.GENERIC, error.message)
    }

    @Test
    fun malformedSuccessBodyIsBadResponse() = runBlocking<Unit> {
        server.enqueue(MockResponse().setResponseCode(200).setBody("không phải json"))
        assertEquals(CODE_BAD_RESPONSE, apiFailure { api().login("lan@example.com", "x") }.code)
    }

    @Test
    fun unreachableServerIsNetworkError() = runBlocking<Unit> {
        val api = api()
        server.shutdown()

        val error = apiFailure { api.login("lan@example.com", "x") }

        assertEquals(CODE_NETWORK, error.code)
        assertEquals(AuthMessages.NETWORK, error.message)
    }
}
```

- [ ] **Step 2: Chạy test để thấy fail**

Run: `./gradlew testDebugUnitTest --tests "*HttpAuthApiTest"`
Expected: FAIL, lỗi compile `Unresolved reference: HttpAuthApi`.

- [ ] **Step 3: Viết `$PKG/auth/AuthApi.kt`**

```kotlin
package com.example.vnculturevoicebot.auth

import java.io.IOException
import java.util.concurrent.TimeUnit
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody

interface AuthApi {
    suspend fun register(email: String, password: String, displayName: String)
    suspend fun verifyEmail(email: String, code: String): TokenResponse
    suspend fun resendOtp(email: String, purpose: String)
    suspend fun login(email: String, password: String): TokenResponse
    suspend fun refresh(refreshToken: String): TokenResponse
    suspend fun logout(refreshToken: String)
    suspend fun forgotPassword(email: String)
    suspend fun resetPassword(email: String, code: String, newPassword: String)
    suspend fun google(idToken: String): TokenResponse
}

class HttpAuthApi(
    baseUrl: String,
    private val client: OkHttpClient = OkHttpClient.Builder().callTimeout(20, TimeUnit.SECONDS).build(),
) : AuthApi {

    private val base = baseUrl.trimEnd('/')
    private val json = Json { ignoreUnknownKeys = true }
    private val jsonType = "application/json; charset=utf-8".toMediaType()

    override suspend fun register(email: String, password: String, displayName: String) {
        post(
            "/auth/register",
            buildJsonObject {
                put("email", email)
                put("password", password)
                put("display_name", displayName)
            },
        )
    }

    override suspend fun verifyEmail(email: String, code: String): TokenResponse = tokens(
        post("/auth/verify-email", buildJsonObject { put("email", email); put("code", code) }),
    )

    override suspend fun resendOtp(email: String, purpose: String) {
        post("/auth/resend-otp", buildJsonObject { put("email", email); put("purpose", purpose) })
    }

    override suspend fun login(email: String, password: String): TokenResponse = tokens(
        post("/auth/login", buildJsonObject { put("email", email); put("password", password) }),
    )

    override suspend fun refresh(refreshToken: String): TokenResponse = tokens(
        post("/auth/refresh", buildJsonObject { put("refresh_token", refreshToken) }),
    )

    override suspend fun logout(refreshToken: String) {
        post("/auth/logout", buildJsonObject { put("refresh_token", refreshToken) })
    }

    override suspend fun forgotPassword(email: String) {
        post("/auth/forgot-password", buildJsonObject { put("email", email) })
    }

    override suspend fun resetPassword(email: String, code: String, newPassword: String) {
        post(
            "/auth/reset-password",
            buildJsonObject {
                put("email", email)
                put("code", code)
                put("new_password", newPassword)
            },
        )
    }

    override suspend fun google(idToken: String): TokenResponse = tokens(
        post("/auth/google", buildJsonObject { put("id_token", idToken) }),
    )

    private fun tokens(text: String): TokenResponse = try {
        json.decodeFromString(TokenResponse.serializer(), text)
    } catch (e: SerializationException) {
        throw ApiException(CODE_BAD_RESPONSE, AuthMessages.GENERIC)
    }

    private suspend fun post(path: String, body: JsonObject): String = withContext(Dispatchers.IO) {
        val request = Request.Builder()
            .url(base + path)
            .post(body.toString().toRequestBody(jsonType))
            .build()
        try {
            client.newCall(request).execute().use { response ->
                val text = response.body?.string().orEmpty()
                if (!response.isSuccessful) throw apiError(response.code, text, response.header("Retry-After"))
                text
            }
        } catch (e: IOException) {
            throw ApiException(CODE_NETWORK, AuthMessages.NETWORK)
        }
    }

    private fun apiError(status: Int, text: String, retryAfterHeader: String?): ApiException {
        val parsed = runCatching { json.decodeFromString(ErrorEnvelope.serializer(), text).error }.getOrNull()
        if (parsed != null && parsed.code.isNotEmpty()) {
            return ApiException(
                code = parsed.code,
                message = parsed.message.ifBlank { AuthMessages.GENERIC },
                status = status,
                retryAfter = parsed.retryAfter ?: retryAfterHeader?.toIntOrNull(),
            )
        }
        return ApiException("http_$status", AuthMessages.GENERIC, status)
    }
}
```

- [ ] **Step 4: Chạy test để thấy pass**

Run: `./gradlew testDebugUnitTest --tests "*HttpAuthApiTest"`
Expected: `BUILD SUCCESSFUL`, 9 test pass.

- [ ] **Step 5: Commit**

```bash
cd ..
git add android/app/src/main/java/com/example/vnculturevoicebot/auth/AuthApi.kt android/app/src/test/java/com/example/vnculturevoicebot/auth
git commit -m "feat(android): HTTP auth API client with error mapping" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 4: `TokenStore`, `KeystoreTokenStore` và fake dùng chung cho test

**Files:**
- Create: `$PKG/auth/TokenStore.kt`, `$PKG/auth/KeystoreTokenStore.kt`, `$TEST/auth/Fakes.kt`

`KeystoreTokenStore` gọi API phần cứng nên không có unit test; nó được thử thủ công ở Task 11. Task này chỉ cần compile.

- [ ] **Step 1: Viết `$PKG/auth/TokenStore.kt`**

```kotlin
package com.example.vnculturevoicebot.auth

/** Nơi lưu refresh token giữa các lần mở app. */
interface TokenStore {
    fun load(): String?
    fun save(refreshToken: String)
    fun clear()
}
```

- [ ] **Step 2: Viết `$PKG/auth/KeystoreTokenStore.kt`**

```kotlin
package com.example.vnculturevoicebot.auth

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/** Lưu refresh token đã mã hoá AES-GCM; khoá nằm trong Android Keystore, không bao giờ rời khỏi thiết bị. */
class KeystoreTokenStore(context: Context) : TokenStore {

    private val prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)

    override fun load(): String? {
        val stored = prefs.getString(KEY_TOKEN, null) ?: return null
        // Mất khoá (ví dụ khôi phục sao lưu sang máy khác) hoặc dữ liệu hỏng: coi như chưa đăng nhập.
        return runCatching { decrypt(stored) }.getOrNull()
    }

    override fun save(refreshToken: String) {
        prefs.edit().putString(KEY_TOKEN, encrypt(refreshToken)).apply()
    }

    override fun clear() {
        prefs.edit().remove(KEY_TOKEN).apply()
    }

    private fun secretKey(): SecretKey {
        val keyStore = KeyStore.getInstance(PROVIDER).apply { load(null) }
        (keyStore.getKey(ALIAS, null) as? SecretKey)?.let { return it }
        val generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, PROVIDER)
        generator.init(
            KeyGenParameterSpec.Builder(ALIAS, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setKeySize(256)
                .build()
        )
        return generator.generateKey()
    }

    private fun encrypt(plain: String): String {
        val cipher = Cipher.getInstance(TRANSFORMATION)
        cipher.init(Cipher.ENCRYPT_MODE, secretKey())
        val bytes = cipher.iv + cipher.doFinal(plain.toByteArray(Charsets.UTF_8))
        return Base64.encodeToString(bytes, Base64.NO_WRAP)
    }

    private fun decrypt(stored: String): String {
        val bytes = Base64.decode(stored, Base64.NO_WRAP)
        val iv = bytes.copyOfRange(0, IV_BYTES)
        val body = bytes.copyOfRange(IV_BYTES, bytes.size)
        val cipher = Cipher.getInstance(TRANSFORMATION)
        cipher.init(Cipher.DECRYPT_MODE, secretKey(), GCMParameterSpec(TAG_BITS, iv))
        return String(cipher.doFinal(body), Charsets.UTF_8)
    }

    private companion object {
        const val PREFS = "auth"
        const val KEY_TOKEN = "refresh_token"
        const val PROVIDER = "AndroidKeyStore"
        const val ALIAS = "vnculture_refresh_token_key"
        const val TRANSFORMATION = "AES/GCM/NoPadding"
        const val IV_BYTES = 12
        const val TAG_BITS = 128
    }
}
```

- [ ] **Step 3: Viết `$TEST/auth/Fakes.kt`** (dùng ở Task 5, 6, 8)

```kotlin
package com.example.vnculturevoicebot.auth

import kotlinx.coroutines.delay

class InMemoryTokenStore(var token: String? = null) : TokenStore {
    override fun load(): String? = token
    override fun save(refreshToken: String) {
        token = refreshToken
    }
    override fun clear() {
        token = null
    }
}

fun sampleTokens(
    access: String = "access-1",
    refresh: String = "refresh-1",
    expiresIn: Long = 900,
    email: String = "lan@example.com",
    name: String = "Lan",
) = TokenResponse(access, refresh, expiresIn, UserDto("u1", email, name))

/** AuthApi giả: ghi lại lời gọi; đặt `failure` để mọi lời gọi ném lỗi đó. */
class FakeAuthApi : AuthApi {
    val calls = mutableListOf<String>()
    var failure: ApiException? = null
    var refreshDelayMs = 0L
    private var counter = 0
    var tokens: () -> TokenResponse = {
        counter++
        sampleTokens("access-$counter", "refresh-$counter")
    }

    private fun record(call: String) {
        calls += call
        failure?.let { throw it }
    }

    override suspend fun register(email: String, password: String, displayName: String) = record("register:$email")

    override suspend fun verifyEmail(email: String, code: String): TokenResponse {
        record("verify:$email:$code")
        return tokens()
    }

    override suspend fun resendOtp(email: String, purpose: String) = record("resend:$email:$purpose")

    override suspend fun login(email: String, password: String): TokenResponse {
        record("login:$email")
        return tokens()
    }

    override suspend fun refresh(refreshToken: String): TokenResponse {
        calls += "refresh:$refreshToken"
        if (refreshDelayMs > 0) delay(refreshDelayMs)
        failure?.let { throw it }
        return tokens()
    }

    override suspend fun logout(refreshToken: String) = record("logout:$refreshToken")

    override suspend fun forgotPassword(email: String) = record("forgot:$email")

    override suspend fun resetPassword(email: String, code: String, newPassword: String) =
        record("reset:$email:$code")

    override suspend fun google(idToken: String): TokenResponse {
        record("google:$idToken")
        return tokens()
    }
}
```

- [ ] **Step 4: Kiểm tra compile**

Run: `./gradlew compileDebugKotlin compileDebugUnitTestKotlin`
Expected: `BUILD SUCCESSFUL`.

- [ ] **Step 5: Commit**

```bash
cd ..
git add android/app/src/main/java/com/example/vnculturevoicebot/auth/TokenStore.kt android/app/src/main/java/com/example/vnculturevoicebot/auth/KeystoreTokenStore.kt android/app/src/test/java/com/example/vnculturevoicebot/auth/Fakes.kt
git commit -m "feat(android): Keystore-backed refresh token store and test fakes" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 5: `SessionManager`

Quy tắc: refresh token nằm trong `TokenStore`; access token chỉ nằm trong bộ nhớ. Làm mới khi còn dưới 60 giây là hết hạn, có khoá nên nhiều lời gọi cùng lúc chỉ làm mới một lần. Refresh token bị server từ chối (HTTP 401) thì đăng xuất; lỗi mạng thì giữ nguyên để thử lại.

**Files:**
- Create: `$PKG/auth/SessionManager.kt`
- Test: `$TEST/auth/SessionManagerTest.kt`

- [ ] **Step 1: Viết test `$TEST/auth/SessionManagerTest.kt`**

```kotlin
package com.example.vnculturevoicebot.auth

import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class SessionManagerTest {
    private val api = FakeAuthApi()
    private val store = InMemoryTokenStore()
    private var now = 1_000_000L
    private val manager = SessionManager(api, store) { now }

    private fun refreshCalls() = api.calls.count { it.startsWith("refresh:") }

    @Test
    fun restoreWithoutStoredTokenIsLoggedOut() = runBlocking<Unit> {
        manager.restore()
        assertEquals(AuthState.LoggedOut, manager.state.value)
        assertTrue(api.calls.isEmpty())
    }

    @Test
    fun restoreRefreshesAndLogsIn() = runBlocking<Unit> {
        store.token = "old"
        api.tokens = { sampleTokens("a1", "new") }

        manager.restore()

        assertEquals(AuthState.LoggedIn(UserDto("u1", "lan@example.com", "Lan")), manager.state.value)
        assertEquals("new", store.token)
        assertEquals(listOf("refresh:old"), api.calls)
    }

    @Test
    fun restoreWithRejectedTokenLogsOut() = runBlocking<Unit> {
        store.token = "old"
        api.failure = ApiException(CODE_INVALID_TOKEN, "hết hạn", 401)

        manager.restore()

        assertEquals(AuthState.LoggedOut, manager.state.value)
        assertNull(store.token)
    }

    @Test
    fun restoreNetworkFailureKeepsTokenAndCanRetry() = runBlocking<Unit> {
        store.token = "old"
        api.failure = ApiException(CODE_NETWORK, "mất mạng")

        manager.restore()

        assertEquals(AuthState.RestoreFailed("mất mạng"), manager.state.value)
        assertEquals("old", store.token)

        api.failure = null
        manager.restore()
        assertTrue(manager.state.value is AuthState.LoggedIn)
    }

    @Test
    fun restoreIsNoOpWhenAlreadyLoggedIn() = runBlocking<Unit> {
        manager.onLoggedIn(sampleTokens())
        manager.restore()
        assertTrue(api.calls.isEmpty())
    }

    @Test
    fun onLoggedInStoresRefreshTokenAndPublishesUser() = runBlocking<Unit> {
        manager.onLoggedIn(sampleTokens(refresh = "r9"))
        assertEquals("r9", store.token)
        assertEquals(AuthState.LoggedIn(UserDto("u1", "lan@example.com", "Lan")), manager.state.value)
    }

    @Test
    fun accessTokenIsCachedUntilNearExpiry() = runBlocking<Unit> {
        manager.onLoggedIn(sampleTokens(access = "a1", expiresIn = 900))

        assertEquals("a1", manager.accessToken(false))
        now += 839_000 // còn 61 giây
        assertEquals("a1", manager.accessToken(false))
        assertEquals(0, refreshCalls())

        now += 1_000 // còn 60 giây: đã trong ngưỡng làm mới
        api.tokens = { sampleTokens("a2", "r2") }
        assertEquals("a2", manager.accessToken(false))
        assertEquals(1, refreshCalls())
    }

    @Test
    fun forceRefreshAlwaysRefreshes() = runBlocking<Unit> {
        manager.onLoggedIn(sampleTokens(access = "a1", refresh = "r1"))
        api.tokens = { sampleTokens("a2", "r2") }

        assertEquals("a2", manager.accessToken(true))
        assertEquals(listOf("refresh:r1"), api.calls)
        assertEquals("r2", store.token)
    }

    @Test
    fun concurrentCallsRefreshOnlyOnce() = runBlocking<Unit> {
        store.token = "r1"
        api.refreshDelayMs = 50

        val results = coroutineScope { (1..5).map { async { manager.accessToken(false) } }.awaitAll() }

        assertEquals(1, results.toSet().size)
        assertEquals(1, refreshCalls())
    }

    @Test
    fun accessTokenWithoutStoredTokenThrowsAndLogsOut() = runBlocking<Unit> {
        val error = apiFailure { manager.accessToken(false) }
        assertEquals(CODE_INVALID_TOKEN, error.code)
        assertEquals(AuthState.LoggedOut, manager.state.value)
    }

    @Test
    fun rejectedRefreshWhileFetchingTokenLogsOut() = runBlocking<Unit> {
        manager.onLoggedIn(sampleTokens(expiresIn = 900))
        now += 900_000
        api.failure = ApiException(CODE_INVALID_TOKEN, "hết hạn", 401)

        val error = apiFailure { manager.accessToken(false) }

        assertEquals(401, error.status)
        assertEquals(AuthState.LoggedOut, manager.state.value)
        assertNull(store.token)
    }

    @Test
    fun networkFailureWhileRefreshingKeepsSession() = runBlocking<Unit> {
        manager.onLoggedIn(sampleTokens(expiresIn = 900))
        now += 900_000
        api.failure = ApiException(CODE_NETWORK, "mất mạng")

        apiFailure { manager.accessToken(false) }

        assertTrue(manager.state.value is AuthState.LoggedIn)
        assertEquals("refresh-1", store.token)
    }

    @Test
    fun logoutClearsLocalStateAndRevokesOnServer() = runBlocking<Unit> {
        manager.onLoggedIn(sampleTokens(refresh = "r1"))

        manager.logout()

        assertEquals(AuthState.LoggedOut, manager.state.value)
        assertNull(store.token)
        assertEquals(listOf("logout:r1"), api.calls)
    }

    @Test
    fun logoutIgnoresServerFailure() = runBlocking<Unit> {
        manager.onLoggedIn(sampleTokens(refresh = "r1"))
        api.failure = ApiException(CODE_NETWORK, "mất mạng")

        manager.logout()

        assertEquals(AuthState.LoggedOut, manager.state.value)
        assertNull(store.token)
    }
}
```

- [ ] **Step 2: Chạy test để thấy fail**

Run: `./gradlew testDebugUnitTest --tests "*SessionManagerTest"`
Expected: FAIL, lỗi compile `Unresolved reference: SessionManager`.

- [ ] **Step 3: Viết `$PKG/auth/SessionManager.kt`**

```kotlin
package com.example.vnculturevoicebot.auth

import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

sealed interface AuthState {
    /** Đang khôi phục phiên đăng nhập khi mở app. */
    data object Restoring : AuthState

    /** Khôi phục thất bại vì lỗi mạng (refresh token vẫn còn, có thể thử lại). */
    data class RestoreFailed(val message: String) : AuthState

    data object LoggedOut : AuthState
    data class LoggedIn(val user: UserDto) : AuthState
}

interface AccessTokenProvider {
    /** Trả về access token còn hạn; ném ApiException nếu không lấy được. */
    suspend fun accessToken(forceRefresh: Boolean): String
}

class SessionManager(
    private val api: AuthApi,
    private val store: TokenStore,
    private val clock: () -> Long = System::currentTimeMillis,
) : AccessTokenProvider {

    private val _state = MutableStateFlow<AuthState>(AuthState.Restoring)
    val state: StateFlow<AuthState> = _state.asStateFlow()

    private val mutex = Mutex()
    private var accessToken: String? = null
    private var expiresAtMs = 0L

    /** Gọi khi mở app: dùng refresh token đã lưu để vào thẳng app. */
    suspend fun restore() {
        mutex.withLock {
            if (_state.value is AuthState.LoggedIn) return@withLock
            val refresh = store.load()
            if (refresh == null) {
                _state.value = AuthState.LoggedOut
                return@withLock
            }
            _state.value = AuthState.Restoring
            try {
                refreshLocked(refresh)
            } catch (e: ApiException) {
                if (_state.value !is AuthState.LoggedOut) {
                    _state.value = AuthState.RestoreFailed(e.message ?: AuthMessages.NETWORK)
                }
            }
        }
    }

    /** Gọi sau khi đăng nhập, xác nhận email hoặc đăng nhập Google thành công. */
    suspend fun onLoggedIn(response: TokenResponse) {
        mutex.withLock { applyLocked(response) }
    }

    override suspend fun accessToken(forceRefresh: Boolean): String = mutex.withLock {
        val current = accessToken
        if (!forceRefresh && current != null && clock() < expiresAtMs - REFRESH_MARGIN_MS) {
            return@withLock current
        }
        val refresh = store.load()
        if (refresh == null) {
            clearLocked()
            throw ApiException(CODE_INVALID_TOKEN, AuthMessages.SESSION_EXPIRED, 401)
        }
        refreshLocked(refresh).accessToken
    }

    suspend fun logout() {
        val refresh = store.load()
        mutex.withLock { clearLocked() }
        if (refresh != null) {
            try {
                api.logout(refresh)
            } catch (_: ApiException) {
                // Thu hồi phía server chỉ là cố gắng tối đa; phiên cục bộ đã bị xoá.
            }
        }
    }

    private suspend fun refreshLocked(refresh: String): TokenResponse {
        try {
            val response = api.refresh(refresh)
            applyLocked(response)
            return response
        } catch (e: ApiException) {
            if (e.status == 401 || e.code == CODE_INVALID_TOKEN) clearLocked()
            throw e
        }
    }

    private fun applyLocked(response: TokenResponse) {
        accessToken = response.accessToken
        expiresAtMs = clock() + response.expiresIn * 1000
        store.save(response.refreshToken)
        _state.value = AuthState.LoggedIn(response.user)
    }

    private fun clearLocked() {
        accessToken = null
        expiresAtMs = 0
        store.clear()
        _state.value = AuthState.LoggedOut
    }

    private companion object {
        const val REFRESH_MARGIN_MS = 60_000L
    }
}
```

- [ ] **Step 4: Chạy test để thấy pass**

Run: `./gradlew testDebugUnitTest --tests "*SessionManagerTest"`
Expected: `BUILD SUCCESSFUL`, 13 test pass.

- [ ] **Step 5: Commit**

```bash
cd ..
git add android/app/src/main/java/com/example/vnculturevoicebot/auth/SessionManager.kt android/app/src/test/java/com/example/vnculturevoicebot/auth/SessionManagerTest.kt
git commit -m "feat(android): session manager with single-flight token refresh" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 6: `AuthRepository` và `GoogleSignIn`

**Files:**
- Create: `$PKG/auth/AuthRepository.kt`, `$PKG/auth/GoogleSignIn.kt`
- Test: `$TEST/auth/AuthRepositoryTest.kt`

- [ ] **Step 1: Viết test `$TEST/auth/AuthRepositoryTest.kt`**

```kotlin
package com.example.vnculturevoicebot.auth

import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class AuthRepositoryTest {
    private val api = FakeAuthApi()
    private val store = InMemoryTokenStore()
    private val session = SessionManager(api, store)
    private val repository = DefaultAuthRepository(api, session)

    @Test
    fun loginLogsTheSessionIn() = runBlocking<Unit> {
        api.tokens = { sampleTokens(refresh = "r1") }

        repository.login("lan@example.com", "mat-khau-1")

        assertTrue(session.state.value is AuthState.LoggedIn)
        assertEquals("r1", store.token)
        assertEquals(listOf("login:lan@example.com"), api.calls)
    }

    @Test
    fun verifyEmailAndGoogleAlsoLogIn() = runBlocking<Unit> {
        repository.verifyEmail("lan@example.com", "123456")
        assertTrue(session.state.value is AuthState.LoggedIn)
        session.logout()

        repository.googleLogin("id-token")
        assertTrue(session.state.value is AuthState.LoggedIn)
        assertTrue(api.calls.containsAll(listOf("verify:lan@example.com:123456", "google:id-token")))
    }

    @Test
    fun failedLoginPropagatesAndKeepsSessionLoggedOut() = runBlocking<Unit> {
        session.restore()
        api.failure = ApiException("invalid_credentials", "Sai mật khẩu", 401)

        val error = apiFailure { repository.login("lan@example.com", "sai") }

        assertEquals("invalid_credentials", error.code)
        assertEquals(AuthState.LoggedOut, session.state.value)
        assertNull(store.token)
    }

    @Test
    fun registerResendForgotAndResetDelegateToApi() = runBlocking<Unit> {
        repository.register("lan@example.com", "mat-khau-1", "Lan")
        repository.resendOtp("lan@example.com", OtpPurpose.VERIFY_EMAIL)
        repository.resendOtp("lan@example.com", OtpPurpose.RESET_PASSWORD)
        repository.forgotPassword("lan@example.com")
        repository.resetPassword("lan@example.com", "123456", "mat-khau-moi")

        assertEquals(
            listOf(
                "register:lan@example.com",
                "resend:lan@example.com:verify_email",
                "resend:lan@example.com:reset_password",
                "forgot:lan@example.com",
                "reset:lan@example.com:123456",
            ),
            api.calls,
        )
        assertTrue(session.state.value !is AuthState.LoggedIn)
    }

    @Test
    fun logoutDelegatesToSession() = runBlocking<Unit> {
        repository.login("lan@example.com", "mat-khau-1")
        repository.logout()
        assertEquals(AuthState.LoggedOut, session.state.value)
    }
}
```

- [ ] **Step 2: Chạy test để thấy fail**

Run: `./gradlew testDebugUnitTest --tests "*AuthRepositoryTest"`
Expected: FAIL, lỗi compile `Unresolved reference: DefaultAuthRepository`.

- [ ] **Step 3: Viết code**

`$PKG/auth/AuthRepository.kt`:
```kotlin
package com.example.vnculturevoicebot.auth

enum class OtpPurpose(val wire: String) {
    VERIFY_EMAIL("verify_email"),
    RESET_PASSWORD("reset_password"),
}

/** Mọi thao tác tài khoản mà màn hình cần. Lỗi được ném dưới dạng ApiException. */
interface AuthRepository {
    suspend fun login(email: String, password: String)
    suspend fun register(email: String, password: String, displayName: String)
    suspend fun verifyEmail(email: String, code: String)
    suspend fun resendOtp(email: String, purpose: OtpPurpose)
    suspend fun forgotPassword(email: String)
    suspend fun resetPassword(email: String, code: String, newPassword: String)
    suspend fun googleLogin(idToken: String)
    suspend fun logout()
}

class DefaultAuthRepository(
    private val api: AuthApi,
    private val session: SessionManager,
) : AuthRepository {

    override suspend fun login(email: String, password: String) {
        session.onLoggedIn(api.login(email, password))
    }

    override suspend fun register(email: String, password: String, displayName: String) {
        api.register(email, password, displayName)
    }

    override suspend fun verifyEmail(email: String, code: String) {
        session.onLoggedIn(api.verifyEmail(email, code))
    }

    override suspend fun resendOtp(email: String, purpose: OtpPurpose) {
        api.resendOtp(email, purpose.wire)
    }

    override suspend fun forgotPassword(email: String) {
        api.forgotPassword(email)
    }

    override suspend fun resetPassword(email: String, code: String, newPassword: String) {
        api.resetPassword(email, code, newPassword)
    }

    override suspend fun googleLogin(idToken: String) {
        session.onLoggedIn(api.google(idToken))
    }

    override suspend fun logout() {
        session.logout()
    }
}
```

`$PKG/auth/GoogleSignIn.kt`:
```kotlin
package com.example.vnculturevoicebot.auth

import android.app.Activity
import android.content.Context
import androidx.credentials.CredentialManager
import androidx.credentials.CustomCredential
import androidx.credentials.GetCredentialRequest
import androidx.credentials.exceptions.GetCredentialCancellationException
import androidx.credentials.exceptions.GetCredentialException
import androidx.credentials.exceptions.NoCredentialException
import com.google.android.libraries.identity.googleid.GetSignInWithGoogleOption
import com.google.android.libraries.identity.googleid.GoogleIdTokenCredential
import com.google.android.libraries.identity.googleid.GoogleIdTokenParsingException

sealed interface GoogleResult {
    data class Token(val idToken: String) : GoogleResult
    data object Cancelled : GoogleResult
    data class Failure(val message: String) : GoogleResult
}

interface GoogleSignIn {
    /** Hiện hộp thoại chọn tài khoản Google và trả về ID token để gửi lên server. */
    suspend fun getIdToken(activity: Activity): GoogleResult
}

object GoogleMessages {
    const val NOT_CONFIGURED = "Chưa cấu hình đăng nhập Google cho ứng dụng này."
    const val NO_ACCOUNT = "Không tìm thấy tài khoản Google trên thiết bị."
    const val FAILED = "Đăng nhập Google không thành công. Hãy thử lại."
}

class AndroidGoogleSignIn(context: Context, private val serverClientId: String) : GoogleSignIn {

    private val credentialManager = CredentialManager.create(context)

    override suspend fun getIdToken(activity: Activity): GoogleResult {
        if (serverClientId.isBlank()) return GoogleResult.Failure(GoogleMessages.NOT_CONFIGURED)
        val option = GetSignInWithGoogleOption.Builder(serverClientId).build()
        val request = GetCredentialRequest.Builder().addCredentialOption(option).build()
        return try {
            val credential = credentialManager.getCredential(activity, request).credential
            if (credential is CustomCredential &&
                credential.type == GoogleIdTokenCredential.TYPE_GOOGLE_ID_TOKEN_CREDENTIAL
            ) {
                GoogleResult.Token(GoogleIdTokenCredential.createFrom(credential.data).idToken)
            } else {
                GoogleResult.Failure(GoogleMessages.FAILED)
            }
        } catch (e: GetCredentialCancellationException) {
            GoogleResult.Cancelled
        } catch (e: NoCredentialException) {
            GoogleResult.Failure(GoogleMessages.NO_ACCOUNT)
        } catch (e: GetCredentialException) {
            GoogleResult.Failure(GoogleMessages.FAILED)
        } catch (e: GoogleIdTokenParsingException) {
            GoogleResult.Failure(GoogleMessages.FAILED)
        }
    }
}
```

- [ ] **Step 4: Chạy test để thấy pass**

Run: `./gradlew testDebugUnitTest --tests "*AuthRepositoryTest"`
Expected: `BUILD SUCCESSFUL`, 5 test pass. Sau đó `./gradlew compileDebugKotlin` phải thành công (kiểm tra `AndroidGoogleSignIn` biên dịch được).

- [ ] **Step 5: Commit**

```bash
cd ..
git add android/app/src/main/java/com/example/vnculturevoicebot/auth/AuthRepository.kt android/app/src/main/java/com/example/vnculturevoicebot/auth/GoogleSignIn.kt android/app/src/test/java/com/example/vnculturevoicebot/auth/AuthRepositoryTest.kt
git commit -m "feat(android): auth repository and Google sign-in via Credential Manager" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 7: Phiên nói chuyện dùng JWT (`VoiceConnector.connect(token)`, `VoiceViewModel`)

Thay đổi so với Plan 2:
- `VoiceConnector.connect(token)`; `OkHttpVoiceConnector` không còn giữ token cố định.
- `VoiceViewModel` nhận `AccessTokenProvider`, lấy token trước khi mở WebSocket. Nếu server đóng với mã `4401` thì làm mới token và nối lại **một lần**; lần thứ hai vẫn `4401` thì báo hết hạn.
- Thêm `clear()` (dừng phiên và xoá transcript, dùng khi đăng xuất).

**Files:**
- Modify (ghi đè): `$PKG/voice/VoiceConnection.kt`, `$PKG/voice/OkHttpVoiceConnector.kt`, `$PKG/ui/VoiceViewModel.kt`, `$TEST/ui/Fakes.kt`, `$TEST/ui/VoiceViewModelTest.kt`
- Modify: `$TEST/voice/OkHttpVoiceConnectorTest.kt`

- [ ] **Step 1: Sửa test connector.** Trong `$TEST/voice/OkHttpVoiceConnectorTest.kt` thay hai chỗ:
  - `OkHttpVoiceConnector(url, "secret").connect()` → `OkHttpVoiceConnector(url).connect("secret")`
  - `OkHttpVoiceConnector(url, "secret").connect().events.collect { events += it }` → `OkHttpVoiceConnector(url).connect("secret").events.collect { events += it }`

- [ ] **Step 2: Ghi đè `$TEST/ui/Fakes.kt`**

```kotlin
package com.example.vnculturevoicebot.ui

import com.example.vnculturevoicebot.audio.VoiceAudio
import com.example.vnculturevoicebot.auth.AccessTokenProvider
import com.example.vnculturevoicebot.auth.ApiException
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
    val tokensUsed = mutableListOf<String>()
    val last: FakeConnection get() = connections.last()

    override fun connect(token: String): VoiceConnection {
        tokensUsed += token
        return FakeConnection().also { connections += it }
    }
}

class FakeTokens(var token: String = "token-1", var failure: ApiException? = null) : AccessTokenProvider {
    val requests = mutableListOf<Boolean>()

    override suspend fun accessToken(forceRefresh: Boolean): String {
        requests += forceRefresh
        failure?.let { throw it }
        return if (forceRefresh) "token-refreshed" else token
    }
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

- [ ] **Step 3: Ghi đè `$TEST/ui/VoiceViewModelTest.kt`**

```kotlin
package com.example.vnculturevoicebot.ui

import com.example.vnculturevoicebot.auth.ApiException
import com.example.vnculturevoicebot.auth.CODE_INVALID_TOKEN
import com.example.vnculturevoicebot.auth.CODE_NETWORK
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
    private val tokens = FakeTokens()
    private val vm = VoiceViewModel(connector, audio, tokens)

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
    fun startUsesAccessTokenFromProvider() {
        vm.start()
        assertEquals(listOf(false), tokens.requests)
        assertEquals(listOf("token-1"), connector.tokensUsed)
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
    fun unauthorizedCloseRefreshesTokenAndReconnectsOnce() {
        vm.start()
        connector.last.emit(SocketEvent.Closed(4401, ""))

        assertEquals(listOf(false, true), tokens.requests)
        assertEquals(listOf("token-1", "token-refreshed"), connector.tokensUsed)
        assertEquals(2, connector.connections.size)
        assertEquals(Phase.CONNECTING, vm.state.value.phase)

        connector.last.emit(SocketEvent.Opened)
        server(ServerEvent.State("listening"))
        assertEquals(Phase.LISTENING, vm.state.value.phase)
    }

    @Test
    fun secondUnauthorizedCloseShowsSessionExpired() {
        vm.start()
        connector.last.emit(SocketEvent.Closed(4401, ""))
        connector.last.emit(SocketEvent.Closed(4401, ""))

        assertEquals(Phase.ERROR, vm.state.value.phase)
        assertEquals(VoiceViewModel.MSG_UNAUTHORIZED, vm.state.value.error)
        assertEquals(2, connector.connections.size)
    }

    @Test
    fun tokenFailureShowsSessionExpiredWithoutConnecting() {
        tokens.failure = ApiException(CODE_INVALID_TOKEN, "hết hạn", 401)
        vm.start()
        assertEquals(Phase.ERROR, vm.state.value.phase)
        assertEquals(VoiceViewModel.MSG_UNAUTHORIZED, vm.state.value.error)
        assertTrue(connector.connections.isEmpty())
    }

    @Test
    fun networkErrorWhileFetchingTokenShowsConnectError() {
        tokens.failure = ApiException(CODE_NETWORK, "mất mạng")
        vm.start()
        assertEquals(VoiceViewModel.MSG_CONNECT_FAILED, vm.state.value.error)
        assertTrue(connector.connections.isEmpty())
    }

    @Test
    fun busyCloseShowsBusyMessage() {
        vm.start()
        connector.last.emit(SocketEvent.Closed(4429, ""))
        assertEquals(VoiceViewModel.MSG_BUSY, vm.state.value.error)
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

    @Test
    fun clearStopsSessionAndEmptiesTranscript() {
        startAndOpen()
        server(ServerEvent.Transcript(Role.USER, "Xin chào", true))

        vm.clear()

        assertEquals(Phase.IDLE, vm.state.value.phase)
        assertTrue(vm.state.value.messages.isEmpty())
        assertTrue(connector.last.closed)
    }
}
```

- [ ] **Step 4: Chạy test để thấy fail**

Run: `./gradlew testDebugUnitTest --tests "*VoiceViewModelTest" --tests "*OkHttpVoiceConnectorTest"`
Expected: FAIL, lỗi compile (`connect` chưa nhận token, `VoiceViewModel` chưa nhận provider, chưa có `clear`).

- [ ] **Step 5: Ghi đè `$PKG/voice/VoiceConnection.kt`**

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
    /** Mở kết nối với access token (JWT) đã lấy sẵn. */
    fun connect(token: String): VoiceConnection
}
```

- [ ] **Step 6: Ghi đè `$PKG/voice/OkHttpVoiceConnector.kt`**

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
    private val client: OkHttpClient = OkHttpClient.Builder()
        .pingInterval(20, TimeUnit.SECONDS)
        .build(),
) : VoiceConnector {

    override fun connect(token: String): VoiceConnection {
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

- [ ] **Step 7: Ghi đè `$PKG/ui/VoiceViewModel.kt`**

```kotlin
package com.example.vnculturevoicebot.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.vnculturevoicebot.audio.VoiceAudio
import com.example.vnculturevoicebot.auth.AccessTokenProvider
import com.example.vnculturevoicebot.auth.ApiException
import com.example.vnculturevoicebot.auth.CODE_NETWORK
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
    private val tokens: AccessTokenProvider,
) : ViewModel() {

    private val _state = MutableStateFlow(UiState())
    val state: StateFlow<UiState> = _state.asStateFlow()

    private var connection: VoiceConnection? = null
    private var sessionJob: Job? = null
    private var captureJob: Job? = null
    private var nextId = 0L
    private var authRetried = false

    fun toggle() {
        if (_state.value.sessionActive) stop() else start()
    }

    fun start() {
        if (_state.value.sessionActive) return
        authRetried = false
        _state.update { it.copy(phase = Phase.CONNECTING, error = null) }
        launchSession(forceRefresh = false)
    }

    fun stop() {
        connection?.sendStop()
        teardown()
        _state.update { it.copy(phase = Phase.IDLE, messages = finalized(it.messages)) }
    }

    /** Dừng phiên và xoá transcript (dùng khi đăng xuất). */
    fun clear() {
        stop()
        _state.value = UiState()
    }

    private fun launchSession(forceRefresh: Boolean) {
        sessionJob = viewModelScope.launch {
            val token = try {
                tokens.accessToken(forceRefresh)
            } catch (e: ApiException) {
                fail(if (e.code == CODE_NETWORK) MSG_CONNECT_FAILED else MSG_UNAUTHORIZED)
                return@launch
            }
            val conn = connector.connect(token).also { connection = it }
            conn.events.collect { handle(it, conn) }
        }
    }

    private fun handle(event: SocketEvent, conn: VoiceConnection) {
        when (event) {
            SocketEvent.Opened -> startCapture(conn)
            is SocketEvent.Audio -> audio.play(event.pcm)
            is SocketEvent.Server -> onServerEvent(event.event)
            is SocketEvent.Closed -> onClosed(event.code)
            is SocketEvent.Failure -> fail(MSG_CONNECT_FAILED)
        }
    }

    private fun onClosed(code: Int) {
        when (code) {
            Protocol.CLOSE_UNAUTHORIZED -> {
                if (authRetried) {
                    fail(MSG_UNAUTHORIZED)
                } else {
                    // Access token bị từ chối: làm mới rồi nối lại đúng một lần.
                    authRetried = true
                    dropConnection()
                    launchSession(forceRefresh = true)
                }
            }
            Protocol.CLOSE_BUSY -> fail(MSG_BUSY)
            else -> fail(MSG_CLOSED)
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

    /** Đóng kết nối và âm thanh hiện tại nhưng giữ job phiên (dùng khi nối lại). */
    private fun dropConnection() {
        captureJob?.cancel()
        captureJob = null
        audio.stop()
        connection?.close()
        connection = null
    }

    private fun teardown() {
        dropConnection()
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
        const val MSG_UNAUTHORIZED = "Phiên đăng nhập đã hết hạn. Hãy đăng nhập lại."
        const val MSG_BUSY = "Máy chủ đang bận, vui lòng thử lại sau."
        const val MSG_CLOSED = "Phiên đã kết thúc. Hãy bấm Thử lại."
        const val MSG_MIC_FAILED = "Không mở được micro."
    }
}
```

(Chưa sửa `MainActivity` ở task này: nó vẫn gọi `VoiceViewModel(connector, audio)` nên **build chính chưa biên dịch được tới Task 10**; chỉ chạy test JVM ở bước dưới. Nếu muốn giữ build xanh trong lúc làm, ở Step 8 thêm tạm tham số; xem ghi chú.)

- [ ] **Step 8: Chạy test để thấy pass**

`MainActivity` cũ không còn biên dịch được vì `VoiceViewModel` và `OkHttpVoiceConnector` đổi chữ ký. Để các commit giữa chừng vẫn xanh, **thay tạm** `MainActivity.kt` bằng bản sau (Task 10 sẽ ghi đè bản cuối):

```kotlin
package com.example.vnculturevoicebot

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.material3.Text
import com.example.vnculturevoicebot.ui.theme.VNCultureVoicebotTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent { VNCultureVoicebotTheme { Text("Đang cập nhật màn hình đăng nhập…") } }
    }
}
```

Run: `./gradlew testDebugUnitTest assembleDebug`
Expected: `BUILD SUCCESSFUL`. (`VoiceScreen.kt` vẫn nhận `VoiceViewModel` nên biên dịch bình thường dù chưa có nơi gọi.) Test: `VoiceViewModelTest` 15 test, `OkHttpVoiceConnectorTest` 2 test đều pass.

- [ ] **Step 9: Commit**

```bash
cd ..
git add android/app/src/main/java/com/example/vnculturevoicebot/voice android/app/src/main/java/com/example/vnculturevoicebot/ui/VoiceViewModel.kt android/app/src/main/java/com/example/vnculturevoicebot/MainActivity.kt android/app/src/test/java/com/example/vnculturevoicebot/ui android/app/src/test/java/com/example/vnculturevoicebot/voice
git commit -m "feat(android): voice session authenticates with refreshable access token" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 8: ViewModel đăng nhập, đăng ký, OTP, quên mật khẩu

**Files:**
- Create: `$PKG/ui/auth/FormViewModel.kt`, `LoginViewModel.kt`, `RegisterViewModel.kt`, `OtpViewModel.kt`, `ForgotViewModel.kt`
- Test: `$TEST/ui/auth/FakeAuthRepository.kt`, `LoginViewModelTest.kt`, `RegisterViewModelTest.kt`, `OtpViewModelTest.kt`, `ForgotViewModelTest.kt`

- [ ] **Step 1: Viết `$TEST/ui/auth/FakeAuthRepository.kt`**

```kotlin
package com.example.vnculturevoicebot.ui.auth

import com.example.vnculturevoicebot.auth.ApiException
import com.example.vnculturevoicebot.auth.AuthRepository
import com.example.vnculturevoicebot.auth.OtpPurpose

class FakeAuthRepository : AuthRepository {
    val calls = mutableListOf<String>()
    var failure: ApiException? = null

    private fun record(call: String) {
        calls += call
        failure?.let { throw it }
    }

    override suspend fun login(email: String, password: String) = record("login:$email")
    override suspend fun register(email: String, password: String, displayName: String) =
        record("register:$email:$displayName")
    override suspend fun verifyEmail(email: String, code: String) = record("verify:$email:$code")
    override suspend fun resendOtp(email: String, purpose: OtpPurpose) = record("resend:$email:${purpose.wire}")
    override suspend fun forgotPassword(email: String) = record("forgot:$email")
    override suspend fun resetPassword(email: String, code: String, newPassword: String) =
        record("reset:$email:$code:$newPassword")
    override suspend fun googleLogin(idToken: String) = record("google:$idToken")
    override suspend fun logout() = record("logout")
}
```

- [ ] **Step 2: Viết các test**

`$TEST/ui/auth/LoginViewModelTest.kt`:
```kotlin
package com.example.vnculturevoicebot.ui.auth

import com.example.vnculturevoicebot.auth.ApiException
import com.example.vnculturevoicebot.auth.AuthMessages
import com.example.vnculturevoicebot.auth.CODE_EMAIL_NOT_VERIFIED
import com.example.vnculturevoicebot.auth.GoogleResult
import com.example.vnculturevoicebot.ui.MainDispatcherRule
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

class LoginViewModelTest {
    @get:Rule
    val mainRule = MainDispatcherRule()

    private val repository = FakeAuthRepository()
    private val vm = LoginViewModel(repository)

    private fun fill(email: String = "lan@example.com", password: String = "mat-khau-1") {
        vm.onEmailChange(email)
        vm.onPasswordChange(password)
    }

    @Test
    fun invalidEmailShowsErrorWithoutCallingRepository() {
        fill(email = "khong-phai-email")
        vm.login()
        assertEquals(AuthMessages.EMAIL_INVALID, vm.state.value.error)
        assertTrue(repository.calls.isEmpty())
    }

    @Test
    fun emptyPasswordShowsError() {
        fill(password = "")
        vm.login()
        assertEquals(AuthMessages.PASSWORD_REQUIRED, vm.state.value.error)
        assertTrue(repository.calls.isEmpty())
    }

    @Test
    fun successfulLoginCallsRepositoryWithTrimmedEmail() {
        fill(email = "  lan@example.com ")
        vm.login()
        assertEquals(listOf("login:lan@example.com"), repository.calls)
        assertFalse(vm.state.value.loading)
        assertNull(vm.state.value.error)
    }

    @Test
    fun apiErrorIsShown() {
        fill()
        repository.failure = ApiException("invalid_credentials", "Email hoặc mật khẩu không đúng.", 401)
        vm.login()
        assertEquals("Email hoặc mật khẩu không đúng.", vm.state.value.error)
        assertFalse(vm.state.value.loading)
    }

    @Test
    fun unverifiedEmailEmitsNavigationEventInsteadOfError() = runBlocking<Unit> {
        fill()
        repository.failure = ApiException(CODE_EMAIL_NOT_VERIFIED, "Email chưa xác nhận", 403)

        vm.login()

        assertEquals(LoginEvent.NeedsVerification("lan@example.com"), withTimeout(1_000) { vm.events.first() })
        assertNull(vm.state.value.error)
    }

    @Test
    fun editingFieldsClearsError() {
        fill(email = "sai")
        vm.login()
        vm.onEmailChange("lan@example.com")
        assertNull(vm.state.value.error)
    }

    @Test
    fun googleTokenIsSentToRepository() {
        vm.loginWithGoogle { GoogleResult.Token("id-token") }
        assertEquals(listOf("google:id-token"), repository.calls)
    }

    @Test
    fun googleCancelDoesNothing() {
        vm.loginWithGoogle { GoogleResult.Cancelled }
        assertTrue(repository.calls.isEmpty())
        assertNull(vm.state.value.error)
        assertFalse(vm.state.value.loading)
    }

    @Test
    fun googleFailureShowsMessage() {
        vm.loginWithGoogle { GoogleResult.Failure("Không có tài khoản") }
        assertEquals("Không có tài khoản", vm.state.value.error)
    }
}
```

`$TEST/ui/auth/RegisterViewModelTest.kt`:
```kotlin
package com.example.vnculturevoicebot.ui.auth

import com.example.vnculturevoicebot.auth.ApiException
import com.example.vnculturevoicebot.auth.AuthMessages
import com.example.vnculturevoicebot.auth.CODE_MAIL_SEND_FAILED
import com.example.vnculturevoicebot.ui.MainDispatcherRule
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

class RegisterViewModelTest {
    @get:Rule
    val mainRule = MainDispatcherRule()

    private val repository = FakeAuthRepository()
    private val vm = RegisterViewModel(repository)

    private fun fill(name: String = "Lan", email: String = "lan@example.com", password: String = "mat-khau-1") {
        vm.onDisplayNameChange(name)
        vm.onEmailChange(email)
        vm.onPasswordChange(password)
    }

    @Test
    fun validatesEachField() {
        fill(name = "  ")
        vm.register()
        assertEquals(AuthMessages.NAME_INVALID, vm.state.value.error)

        fill(email = "sai")
        vm.register()
        assertEquals(AuthMessages.EMAIL_INVALID, vm.state.value.error)

        fill(password = "ngan")
        vm.register()
        assertEquals(AuthMessages.PASSWORD_SHORT, vm.state.value.error)

        assertTrue(repository.calls.isEmpty())
    }

    @Test
    fun successNavigatesToOtp() = runBlocking<Unit> {
        fill(name = " Lan ", email = " lan@example.com")

        vm.register()

        assertEquals(listOf("register:lan@example.com:Lan"), repository.calls)
        assertEquals(RegisterEvent.GoToOtp("lan@example.com", null), withTimeout(1_000) { vm.events.first() })
    }

    @Test
    fun mailSendFailureStillNavigatesToOtpWithNotice() = runBlocking<Unit> {
        fill()
        repository.failure = ApiException(CODE_MAIL_SEND_FAILED, "Không gửi được email.", 502)

        vm.register()

        assertEquals(
            RegisterEvent.GoToOtp("lan@example.com", "Không gửi được email."),
            withTimeout(1_000) { vm.events.first() },
        )
        assertEquals(null, vm.state.value.error)
    }

    @Test
    fun otherErrorsStayOnScreen() {
        fill()
        repository.failure = ApiException("email_taken", "Email này đã được đăng ký.", 409)
        vm.register()
        assertEquals("Email này đã được đăng ký.", vm.state.value.error)
    }
}
```

`$TEST/ui/auth/OtpViewModelTest.kt`:
```kotlin
package com.example.vnculturevoicebot.ui.auth

import com.example.vnculturevoicebot.auth.ApiException
import com.example.vnculturevoicebot.auth.AuthMessages
import com.example.vnculturevoicebot.auth.CODE_RATE_LIMITED
import com.example.vnculturevoicebot.ui.MainDispatcherRule
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class OtpViewModelTest {
    @get:Rule
    val mainRule = MainDispatcherRule()

    private val repository = FakeAuthRepository()

    private fun verifyVm(notice: String? = null) =
        OtpViewModel("lan@example.com", OtpMode.VERIFY_EMAIL, repository, notice)

    private fun resetVm() = OtpViewModel("lan@example.com", OtpMode.RESET_PASSWORD, repository)

    @Test
    fun codeKeepsOnlyDigitsAndAtMostSix() {
        val vm = verifyVm()
        vm.onCodeChange("12a3-4")
        assertEquals("1234", vm.state.value.code)
        vm.onCodeChange("1234567890")
        assertEquals("123456", vm.state.value.code)
    }

    @Test
    fun verifyModeSubmitsAutomaticallyAtSixDigits() {
        val vm = verifyVm()
        vm.onCodeChange("12345")
        assertTrue(repository.calls.isEmpty())
        vm.onCodeChange("123456")
        assertEquals(listOf("verify:lan@example.com:123456"), repository.calls)
        assertFalse(vm.state.value.loading)
    }

    @Test
    fun wrongCodeShowsServerMessage() {
        repository.failure = ApiException("otp_invalid", "Mã xác nhận không đúng.", 400)
        val vm = verifyVm()
        vm.onCodeChange("123456")
        assertEquals("Mã xác nhận không đúng.", vm.state.value.error)
    }

    @Test
    fun incompleteCodeIsRejectedOnManualSubmit() {
        val vm = verifyVm()
        vm.onCodeChange("123")
        vm.submit()
        assertEquals(AuthMessages.CODE_INCOMPLETE, vm.state.value.error)
        assertTrue(repository.calls.isEmpty())
    }

    @Test
    fun noticeIsShownInitially() {
        assertEquals("Không gửi được email.", verifyVm("Không gửi được email.").state.value.notice)
    }

    @Test
    fun resetModeNeedsValidPasswordThenFinishes() {
        val vm = resetVm()
        vm.onCodeChange("123456")
        assertTrue(repository.calls.isEmpty()) // không tự gửi ở chế độ đặt lại mật khẩu

        vm.onNewPasswordChange("ngan")
        vm.submit()
        assertEquals(AuthMessages.PASSWORD_SHORT, vm.state.value.error)

        vm.onNewPasswordChange("mat-khau-moi")
        vm.submit()
        assertEquals(listOf("reset:lan@example.com:123456:mat-khau-moi"), repository.calls)
        assertTrue(vm.state.value.done)
    }

    @Test
    fun cooldownCountsDownThenAllowsResend() = runTest {
        val vm = verifyVm()
        assertEquals(60, vm.state.value.cooldownSeconds)

        vm.resend()
        assertTrue(repository.calls.isEmpty()) // đang trong thời gian chờ

        advanceTimeBy(30_000)
        runCurrent()
        assertEquals(30, vm.state.value.cooldownSeconds)
        advanceTimeBy(30_000)
        runCurrent()
        assertEquals(0, vm.state.value.cooldownSeconds)

        vm.resend()
        assertEquals(listOf("resend:lan@example.com:verify_email"), repository.calls)
        assertEquals(AuthMessages.RESENT, vm.state.value.notice)
        assertEquals(60, vm.state.value.cooldownSeconds)
    }

    @Test
    fun rateLimitedResendUsesServerRetryAfter() = runTest {
        val vm = resetVm()
        advanceTimeBy(60_000)
        runCurrent()
        repository.failure = ApiException(CODE_RATE_LIMITED, "Chậm lại", 429, retryAfter = 42)

        vm.resend()

        assertEquals(42, vm.state.value.cooldownSeconds)
        assertEquals("Chậm lại", vm.state.value.error)
        assertEquals(listOf("resend:lan@example.com:reset_password"), repository.calls)
    }
}
```

`$TEST/ui/auth/ForgotViewModelTest.kt`:
```kotlin
package com.example.vnculturevoicebot.ui.auth

import com.example.vnculturevoicebot.auth.ApiException
import com.example.vnculturevoicebot.auth.AuthMessages
import com.example.vnculturevoicebot.ui.MainDispatcherRule
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

class ForgotViewModelTest {
    @get:Rule
    val mainRule = MainDispatcherRule()

    private val repository = FakeAuthRepository()
    private val vm = ForgotViewModel(repository)

    @Test
    fun invalidEmailIsRejected() {
        vm.onEmailChange("sai")
        vm.submit()
        assertEquals(AuthMessages.EMAIL_INVALID, vm.state.value.error)
        assertTrue(repository.calls.isEmpty())
    }

    @Test
    fun successNavigatesToResetOtp() = runBlocking<Unit> {
        vm.onEmailChange(" lan@example.com ")

        vm.submit()

        assertEquals(listOf("forgot:lan@example.com"), repository.calls)
        assertEquals(ForgotEvent.GoToReset("lan@example.com"), withTimeout(1_000) { vm.events.first() })
    }

    @Test
    fun errorIsShown() {
        vm.onEmailChange("lan@example.com")
        repository.failure = ApiException("rate_limited", "Thao tác quá nhanh", 429, retryAfter = 30)
        vm.submit()
        assertEquals("Thao tác quá nhanh", vm.state.value.error)
    }
}
```

- [ ] **Step 3: Chạy test để thấy fail**

Run: `./gradlew testDebugUnitTest --tests "*LoginViewModelTest" --tests "*RegisterViewModelTest" --tests "*OtpViewModelTest" --tests "*ForgotViewModelTest"`
Expected: FAIL, lỗi compile `Unresolved reference: LoginViewModel`.

- [ ] **Step 4: Viết code**

`$PKG/ui/auth/FormViewModel.kt`:
```kotlin
package com.example.vnculturevoicebot.ui.auth

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.vnculturevoicebot.auth.ApiException
import kotlinx.coroutines.launch

/** Khung chung cho các màn hình dạng biểu mẫu: bật/tắt loading và hiển thị ApiException. */
abstract class FormViewModel : ViewModel() {
    protected abstract fun setLoading(loading: Boolean)
    protected abstract fun setError(message: String?)

    protected fun launchAction(block: suspend () -> Unit) {
        setLoading(true)
        setError(null)
        viewModelScope.launch {
            try {
                block()
            } catch (e: ApiException) {
                setError(e.message)
            } finally {
                setLoading(false)
            }
        }
    }
}
```

`$PKG/ui/auth/LoginViewModel.kt`:
```kotlin
package com.example.vnculturevoicebot.ui.auth

import com.example.vnculturevoicebot.auth.ApiException
import com.example.vnculturevoicebot.auth.AuthMessages
import com.example.vnculturevoicebot.auth.AuthRepository
import com.example.vnculturevoicebot.auth.CODE_EMAIL_NOT_VERIFIED
import com.example.vnculturevoicebot.auth.GoogleResult
import com.example.vnculturevoicebot.auth.Validation
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.receiveAsFlow
import kotlinx.coroutines.flow.update

data class LoginUiState(
    val email: String = "",
    val password: String = "",
    val loading: Boolean = false,
    val error: String? = null,
)

sealed interface LoginEvent {
    data class NeedsVerification(val email: String) : LoginEvent
}

class LoginViewModel(private val repository: AuthRepository) : FormViewModel() {
    private val _state = MutableStateFlow(LoginUiState())
    val state: StateFlow<LoginUiState> = _state.asStateFlow()

    private val _events = Channel<LoginEvent>(Channel.BUFFERED)
    val events = _events.receiveAsFlow()

    override fun setLoading(loading: Boolean) = _state.update { it.copy(loading = loading) }
    override fun setError(message: String?) = _state.update { it.copy(error = message) }

    fun onEmailChange(value: String) = _state.update { it.copy(email = value, error = null) }
    fun onPasswordChange(value: String) = _state.update { it.copy(password = value, error = null) }

    fun login() {
        val current = _state.value
        if (current.loading) return
        val email = current.email.trim()
        if (!Validation.isValidEmail(email)) return setError(AuthMessages.EMAIL_INVALID)
        if (current.password.isEmpty()) return setError(AuthMessages.PASSWORD_REQUIRED)
        launchAction {
            try {
                repository.login(email, current.password)
            } catch (e: ApiException) {
                if (e.code == CODE_EMAIL_NOT_VERIFIED) _events.send(LoginEvent.NeedsVerification(email)) else throw e
            }
        }
    }

    /** `fetchIdToken` hiện hộp thoại Google (cần Activity) nên do màn hình truyền vào. */
    fun loginWithGoogle(fetchIdToken: suspend () -> GoogleResult) {
        if (_state.value.loading) return
        launchAction {
            when (val result = fetchIdToken()) {
                is GoogleResult.Token -> repository.googleLogin(result.idToken)
                GoogleResult.Cancelled -> Unit
                is GoogleResult.Failure -> throw ApiException("google_failed", result.message)
            }
        }
    }
}
```

`$PKG/ui/auth/RegisterViewModel.kt`:
```kotlin
package com.example.vnculturevoicebot.ui.auth

import com.example.vnculturevoicebot.auth.ApiException
import com.example.vnculturevoicebot.auth.AuthMessages
import com.example.vnculturevoicebot.auth.AuthRepository
import com.example.vnculturevoicebot.auth.CODE_MAIL_SEND_FAILED
import com.example.vnculturevoicebot.auth.Validation
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.receiveAsFlow
import kotlinx.coroutines.flow.update

data class RegisterUiState(
    val displayName: String = "",
    val email: String = "",
    val password: String = "",
    val loading: Boolean = false,
    val error: String? = null,
)

sealed interface RegisterEvent {
    data class GoToOtp(val email: String, val notice: String? = null) : RegisterEvent
}

class RegisterViewModel(private val repository: AuthRepository) : FormViewModel() {
    private val _state = MutableStateFlow(RegisterUiState())
    val state: StateFlow<RegisterUiState> = _state.asStateFlow()

    private val _events = Channel<RegisterEvent>(Channel.BUFFERED)
    val events = _events.receiveAsFlow()

    override fun setLoading(loading: Boolean) = _state.update { it.copy(loading = loading) }
    override fun setError(message: String?) = _state.update { it.copy(error = message) }

    fun onDisplayNameChange(value: String) = _state.update { it.copy(displayName = value, error = null) }
    fun onEmailChange(value: String) = _state.update { it.copy(email = value, error = null) }
    fun onPasswordChange(value: String) = _state.update { it.copy(password = value, error = null) }

    fun register() {
        val current = _state.value
        if (current.loading) return
        val name = current.displayName.trim()
        val email = current.email.trim()
        if (!Validation.isValidName(name)) return setError(AuthMessages.NAME_INVALID)
        if (!Validation.isValidEmail(email)) return setError(AuthMessages.EMAIL_INVALID)
        if (!Validation.isValidPassword(current.password)) return setError(AuthMessages.PASSWORD_SHORT)
        launchAction {
            try {
                repository.register(email, current.password, name)
                _events.send(RegisterEvent.GoToOtp(email))
            } catch (e: ApiException) {
                // Tài khoản và mã OTP đã được lưu; người dùng bấm "Gửi lại" ở màn hình OTP.
                if (e.code == CODE_MAIL_SEND_FAILED) _events.send(RegisterEvent.GoToOtp(email, e.message)) else throw e
            }
        }
    }
}
```

`$PKG/ui/auth/OtpViewModel.kt`:
```kotlin
package com.example.vnculturevoicebot.ui.auth

import androidx.lifecycle.viewModelScope
import com.example.vnculturevoicebot.auth.ApiException
import com.example.vnculturevoicebot.auth.AuthMessages
import com.example.vnculturevoicebot.auth.AuthRepository
import com.example.vnculturevoicebot.auth.CODE_RATE_LIMITED
import com.example.vnculturevoicebot.auth.OtpPurpose
import com.example.vnculturevoicebot.auth.Validation
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

enum class OtpMode { VERIFY_EMAIL, RESET_PASSWORD }

data class OtpUiState(
    val code: String = "",
    val newPassword: String = "",
    val loading: Boolean = false,
    val error: String? = null,
    val notice: String? = null,
    val cooldownSeconds: Int = 0,
    /** Chỉ dùng ở chế độ đặt lại mật khẩu: đã đổi mật khẩu xong. */
    val done: Boolean = false,
)

class OtpViewModel(
    val email: String,
    val mode: OtpMode,
    private val repository: AuthRepository,
    initialNotice: String? = null,
) : FormViewModel() {

    private val _state = MutableStateFlow(OtpUiState(notice = initialNotice))
    val state: StateFlow<OtpUiState> = _state.asStateFlow()

    private var cooldownJob: Job? = null

    init {
        // Mã vừa được gửi ngay trước khi tới màn hình này.
        startCooldown(DEFAULT_COOLDOWN_S)
    }

    override fun setLoading(loading: Boolean) = _state.update { it.copy(loading = loading) }
    override fun setError(message: String?) = _state.update { it.copy(error = message) }

    fun onCodeChange(raw: String) {
        val digits = raw.filter(Char::isDigit).take(Validation.OTP_LENGTH)
        _state.update { it.copy(code = digits, error = null) }
        if (mode == OtpMode.VERIFY_EMAIL && digits.length == Validation.OTP_LENGTH) submit()
    }

    fun onNewPasswordChange(value: String) = _state.update { it.copy(newPassword = value, error = null) }

    fun submit() {
        val current = _state.value
        if (current.loading) return
        if (current.code.length != Validation.OTP_LENGTH) return setError(AuthMessages.CODE_INCOMPLETE)
        when (mode) {
            OtpMode.VERIFY_EMAIL -> launchAction { repository.verifyEmail(email, current.code) }
            OtpMode.RESET_PASSWORD -> {
                if (!Validation.isValidPassword(current.newPassword)) return setError(AuthMessages.PASSWORD_SHORT)
                launchAction {
                    repository.resetPassword(email, current.code, current.newPassword)
                    _state.update { it.copy(done = true) }
                }
            }
        }
    }

    fun resend() {
        val current = _state.value
        if (current.loading || current.cooldownSeconds > 0) return
        val purpose = if (mode == OtpMode.VERIFY_EMAIL) OtpPurpose.VERIFY_EMAIL else OtpPurpose.RESET_PASSWORD
        launchAction {
            try {
                repository.resendOtp(email, purpose)
                _state.update { it.copy(notice = AuthMessages.RESENT) }
                startCooldown(DEFAULT_COOLDOWN_S)
            } catch (e: ApiException) {
                if (e.code == CODE_RATE_LIMITED) startCooldown(e.retryAfter ?: DEFAULT_COOLDOWN_S)
                throw e
            }
        }
    }

    private fun startCooldown(seconds: Int) {
        cooldownJob?.cancel()
        _state.update { it.copy(cooldownSeconds = seconds) }
        cooldownJob = viewModelScope.launch {
            var left = seconds
            while (left > 0) {
                delay(1_000)
                left--
                _state.update { it.copy(cooldownSeconds = left) }
            }
        }
    }

    private companion object {
        const val DEFAULT_COOLDOWN_S = 60
    }
}
```

`$PKG/ui/auth/ForgotViewModel.kt`:
```kotlin
package com.example.vnculturevoicebot.ui.auth

import com.example.vnculturevoicebot.auth.AuthMessages
import com.example.vnculturevoicebot.auth.AuthRepository
import com.example.vnculturevoicebot.auth.Validation
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.receiveAsFlow
import kotlinx.coroutines.flow.update

data class ForgotUiState(
    val email: String = "",
    val loading: Boolean = false,
    val error: String? = null,
)

sealed interface ForgotEvent {
    data class GoToReset(val email: String) : ForgotEvent
}

class ForgotViewModel(private val repository: AuthRepository) : FormViewModel() {
    private val _state = MutableStateFlow(ForgotUiState())
    val state: StateFlow<ForgotUiState> = _state.asStateFlow()

    private val _events = Channel<ForgotEvent>(Channel.BUFFERED)
    val events = _events.receiveAsFlow()

    override fun setLoading(loading: Boolean) = _state.update { it.copy(loading = loading) }
    override fun setError(message: String?) = _state.update { it.copy(error = message) }

    fun onEmailChange(value: String) = _state.update { it.copy(email = value, error = null) }

    fun submit() {
        val current = _state.value
        if (current.loading) return
        val email = current.email.trim()
        if (!Validation.isValidEmail(email)) return setError(AuthMessages.EMAIL_INVALID)
        launchAction {
            repository.forgotPassword(email)
            _events.send(ForgotEvent.GoToReset(email))
        }
    }
}
```

- [ ] **Step 5: Chạy test để thấy pass**

Run: `./gradlew testDebugUnitTest --tests "*LoginViewModelTest" --tests "*RegisterViewModelTest" --tests "*OtpViewModelTest" --tests "*ForgotViewModelTest"`
Expected: `BUILD SUCCESSFUL`. Nếu `OtpViewModelTest` (`cooldownCountsDownThenAllowsResend` hoặc `rateLimitedResendUsesServerRetryAfter`) fail vì thời gian ảo không khớp (`runTest` không dùng chung scheduler với `Dispatchers.Main`), **dừng và báo** nguyên văn lỗi; không đổi hành vi của ViewModel.

- [ ] **Step 6: Commit**

```bash
cd ..
git add android/app/src/main/java/com/example/vnculturevoicebot/ui/auth android/app/src/test/java/com/example/vnculturevoicebot/ui/auth
git commit -m "feat(android): login, register, OTP and forgot-password view models" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 9: Giao diện đăng nhập, đăng ký, OTP, quên mật khẩu

Các màn hình chỉ có Compose, không có unit test; được kiểm tra ở Task 11 trên điện thoại. Task này cần biên dịch được. `AuthNavHost` cần `AppContainer` nên viết ở Task 10; ở đây tạo các màn hình thành phần.

**Files:**
- Create: `$PKG/ui/ContextExt.kt`, `$PKG/ui/auth/AuthComponents.kt`, `LoginScreen.kt`, `RegisterScreen.kt`, `OtpScreen.kt`, `ForgotScreen.kt`, `SplashScreen.kt`

- [ ] **Step 1: Viết `$PKG/ui/ContextExt.kt`**

```kotlin
package com.example.vnculturevoicebot.ui

import android.app.Activity
import android.content.Context
import android.content.ContextWrapper

fun Context.findActivity(): Activity? {
    var current: Context = this
    while (current is ContextWrapper) {
        if (current is Activity) return current
        current = current.baseContext
    }
    return null
}
```

- [ ] **Step 2: Viết `$PKG/ui/auth/AuthComponents.kt`**

```kotlin
package com.example.vnculturevoicebot.ui.auth

import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.Button
import androidx.compose.material3.CenterAlignedTopAppBar
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AuthScaffold(
    title: String,
    onBack: (() -> Unit)? = null,
    content: @Composable ColumnScope.() -> Unit,
) {
    Scaffold(
        topBar = {
            CenterAlignedTopAppBar(
                title = { Text(title) },
                navigationIcon = {
                    if (onBack != null) {
                        IconButton(onClick = onBack) {
                            Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Quay lại")
                        }
                    }
                },
            )
        },
    ) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .padding(horizontal = 24.dp, vertical = 16.dp)
                .verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(12.dp),
            content = content,
        )
    }
}

@Composable
fun AppTextField(
    value: String,
    onValueChange: (String) -> Unit,
    label: String,
    modifier: Modifier = Modifier,
    keyboardType: KeyboardType = KeyboardType.Text,
    password: Boolean = false,
    enabled: Boolean = true,
    imeAction: ImeAction = ImeAction.Next,
    onDone: (() -> Unit)? = null,
) {
    OutlinedTextField(
        value = value,
        onValueChange = onValueChange,
        modifier = modifier.fillMaxWidth(),
        label = { Text(label) },
        singleLine = true,
        enabled = enabled,
        visualTransformation = if (password) PasswordVisualTransformation() else VisualTransformation.None,
        keyboardOptions = KeyboardOptions(
            keyboardType = if (password) KeyboardType.Password else keyboardType,
            imeAction = imeAction,
        ),
        keyboardActions = KeyboardActions(onDone = { onDone?.invoke() }),
    )
}

@Composable
fun PrimaryButton(text: String, onClick: () -> Unit, loading: Boolean = false, enabled: Boolean = true) {
    Button(
        onClick = onClick,
        enabled = enabled && !loading,
        modifier = Modifier
            .fillMaxWidth()
            .height(48.dp),
    ) {
        if (loading) {
            CircularProgressIndicator(
                modifier = Modifier.size(20.dp),
                strokeWidth = 2.dp,
                color = MaterialTheme.colorScheme.onPrimary,
            )
        } else {
            Text(text)
        }
    }
}

@Composable
fun MessageText(error: String? = null, notice: String? = null) {
    error?.let { Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodyMedium) }
    notice?.let { Text(it, color = MaterialTheme.colorScheme.primary, style = MaterialTheme.typography.bodyMedium) }
}
```

- [ ] **Step 3: Viết `$PKG/ui/auth/LoginScreen.kt`**

```kotlin
package com.example.vnculturevoicebot.ui.auth

import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.example.vnculturevoicebot.auth.GoogleSignIn
import com.example.vnculturevoicebot.ui.findActivity

@Composable
fun LoginScreen(
    viewModel: LoginViewModel,
    googleSignIn: GoogleSignIn,
    onRegister: () -> Unit,
    onForgot: () -> Unit,
    onNeedsVerification: (String) -> Unit,
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val activity = LocalContext.current.findActivity()

    LaunchedEffect(Unit) {
        viewModel.events.collect { event ->
            if (event is LoginEvent.NeedsVerification) onNeedsVerification(event.email)
        }
    }

    AuthScaffold(title = "Đăng nhập") {
        Text("Hướng dẫn viên Văn hoá Việt", style = MaterialTheme.typography.titleLarge)
        AppTextField(
            value = state.email,
            onValueChange = viewModel::onEmailChange,
            label = "Email",
            keyboardType = KeyboardType.Email,
            enabled = !state.loading,
        )
        AppTextField(
            value = state.password,
            onValueChange = viewModel::onPasswordChange,
            label = "Mật khẩu",
            password = true,
            enabled = !state.loading,
            imeAction = ImeAction.Done,
            onDone = viewModel::login,
        )
        MessageText(error = state.error)
        PrimaryButton("Đăng nhập", onClick = viewModel::login, loading = state.loading)
        OutlinedButton(
            onClick = {
                if (activity != null) viewModel.loginWithGoogle { googleSignIn.getIdToken(activity) }
            },
            enabled = !state.loading && activity != null,
            modifier = Modifier
                .fillMaxWidth()
                .height(48.dp),
        ) {
            Text("Đăng nhập với Google")
        }
        TextButton(onClick = onForgot, enabled = !state.loading) { Text("Quên mật khẩu?") }
        TextButton(onClick = onRegister, enabled = !state.loading) { Text("Chưa có tài khoản? Đăng ký") }
    }
}
```

- [ ] **Step 4: Viết `$PKG/ui/auth/RegisterScreen.kt`**

```kotlin
package com.example.vnculturevoicebot.ui.auth

import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun RegisterScreen(
    viewModel: RegisterViewModel,
    onBack: () -> Unit,
    onOtp: (email: String, notice: String?) -> Unit,
) {
    val state by viewModel.state.collectAsStateWithLifecycle()

    LaunchedEffect(Unit) {
        viewModel.events.collect { event ->
            if (event is RegisterEvent.GoToOtp) onOtp(event.email, event.notice)
        }
    }

    AuthScaffold(title = "Đăng ký", onBack = onBack) {
        AppTextField(
            value = state.displayName,
            onValueChange = viewModel::onDisplayNameChange,
            label = "Tên hiển thị",
            enabled = !state.loading,
        )
        AppTextField(
            value = state.email,
            onValueChange = viewModel::onEmailChange,
            label = "Email",
            keyboardType = KeyboardType.Email,
            enabled = !state.loading,
        )
        AppTextField(
            value = state.password,
            onValueChange = viewModel::onPasswordChange,
            label = "Mật khẩu (ít nhất 8 ký tự)",
            password = true,
            enabled = !state.loading,
            imeAction = ImeAction.Done,
            onDone = viewModel::register,
        )
        MessageText(error = state.error)
        PrimaryButton("Đăng ký", onClick = viewModel::register, loading = state.loading)
    }
}
```

- [ ] **Step 5: Viết `$PKG/ui/auth/OtpScreen.kt`**

```kotlin
package com.example.vnculturevoicebot.ui.auth

import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun OtpScreen(viewModel: OtpViewModel, onBack: () -> Unit, onDone: () -> Unit) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val resetMode = viewModel.mode == OtpMode.RESET_PASSWORD

    AuthScaffold(title = if (resetMode) "Đặt lại mật khẩu" else "Xác nhận email", onBack = onBack) {
        if (state.done) {
            Text("Đã đổi mật khẩu. Hãy đăng nhập bằng mật khẩu mới.")
            PrimaryButton("Về màn hình đăng nhập", onClick = onDone)
            return@AuthScaffold
        }
        Text("Chúng tôi đã gửi mã 6 số tới ${viewModel.email}. Mã có hiệu lực trong 10 phút.")
        AppTextField(
            value = state.code,
            onValueChange = viewModel::onCodeChange,
            label = "Mã xác nhận",
            keyboardType = KeyboardType.NumberPassword,
            enabled = !state.loading,
            imeAction = if (resetMode) ImeAction.Next else ImeAction.Done,
            onDone = viewModel::submit,
        )
        if (resetMode) {
            AppTextField(
                value = state.newPassword,
                onValueChange = viewModel::onNewPasswordChange,
                label = "Mật khẩu mới (ít nhất 8 ký tự)",
                password = true,
                enabled = !state.loading,
                imeAction = ImeAction.Done,
                onDone = viewModel::submit,
            )
        }
        MessageText(error = state.error, notice = state.notice)
        PrimaryButton(
            text = if (resetMode) "Đổi mật khẩu" else "Xác nhận",
            onClick = viewModel::submit,
            loading = state.loading,
        )
        TextButton(onClick = viewModel::resend, enabled = !state.loading && state.cooldownSeconds == 0) {
            Text(if (state.cooldownSeconds > 0) "Gửi lại mã sau ${state.cooldownSeconds}s" else "Gửi lại mã")
        }
    }
}
```

- [ ] **Step 6: Viết `$PKG/ui/auth/ForgotScreen.kt`**

```kotlin
package com.example.vnculturevoicebot.ui.auth

import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun ForgotScreen(viewModel: ForgotViewModel, onBack: () -> Unit, onReset: (email: String) -> Unit) {
    val state by viewModel.state.collectAsStateWithLifecycle()

    LaunchedEffect(Unit) {
        viewModel.events.collect { event ->
            if (event is ForgotEvent.GoToReset) onReset(event.email)
        }
    }

    AuthScaffold(title = "Quên mật khẩu", onBack = onBack) {
        Text("Nhập email đã đăng ký. Nếu email tồn tại, chúng tôi sẽ gửi mã 6 số để đặt lại mật khẩu.")
        AppTextField(
            value = state.email,
            onValueChange = viewModel::onEmailChange,
            label = "Email",
            keyboardType = KeyboardType.Email,
            enabled = !state.loading,
            imeAction = ImeAction.Done,
            onDone = viewModel::submit,
        )
        MessageText(error = state.error)
        PrimaryButton("Gửi mã", onClick = viewModel::submit, loading = state.loading)
    }
}
```

- [ ] **Step 7: Viết `$PKG/ui/auth/SplashScreen.kt`**

```kotlin
package com.example.vnculturevoicebot.ui.auth

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp

/** Màn hình chờ khi khôi phục phiên; có nút "Thử lại" khi lỗi mạng. */
@Composable
fun SplashScreen(message: String, onRetry: (() -> Unit)?) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp, Alignment.CenterVertically),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        if (onRetry == null) CircularProgressIndicator()
        Text(message, textAlign = TextAlign.Center)
        if (onRetry != null) Button(onClick = onRetry) { Text("Thử lại") }
    }
}
```

- [ ] **Step 8: Kiểm tra compile**

Run: `./gradlew compileDebugKotlin`
Expected: `BUILD SUCCESSFUL`. Nếu `Icons.AutoMirrored.Filled.ArrowBack` hoặc `KeyboardType.NumberPassword` không tồn tại ở phiên bản Compose này, **dừng và báo** lỗi chính xác để chọn API thay thế.

- [ ] **Step 9: Commit**

```bash
cd ..
git add android/app/src/main/java/com/example/vnculturevoicebot/ui
git commit -m "feat(android): login, register, OTP, forgot-password and splash screens" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 10: Nối tất cả: `AppContainer`, điều hướng, màn hình chính, `MainActivity`

**Files:**
- Create: `$PKG/AppContainer.kt`, `$PKG/VoicebotApp.kt`, `$PKG/ui/auth/AuthNavHost.kt`, `$PKG/ui/AppRoot.kt`, `$PKG/ui/HomeScreen.kt`
- Modify (ghi đè): `$PKG/MainActivity.kt`, `$PKG/ui/VoiceScreen.kt`, `android/app/src/main/AndroidManifest.xml`
- Modify: `android/app/build.gradle.kts`, `android/local.properties` (xoá `app.token`, không in nội dung), `README.md`

- [ ] **Step 1: Viết `$PKG/AppContainer.kt`**

```kotlin
package com.example.vnculturevoicebot

import android.content.Context
import com.example.vnculturevoicebot.audio.AndroidVoiceAudio
import com.example.vnculturevoicebot.audio.VoiceAudio
import com.example.vnculturevoicebot.auth.AndroidGoogleSignIn
import com.example.vnculturevoicebot.auth.AuthApi
import com.example.vnculturevoicebot.auth.AuthRepository
import com.example.vnculturevoicebot.auth.DefaultAuthRepository
import com.example.vnculturevoicebot.auth.GoogleSignIn
import com.example.vnculturevoicebot.auth.HttpAuthApi
import com.example.vnculturevoicebot.auth.KeystoreTokenStore
import com.example.vnculturevoicebot.auth.SessionManager
import com.example.vnculturevoicebot.auth.TokenStore
import com.example.vnculturevoicebot.voice.OkHttpVoiceConnector
import com.example.vnculturevoicebot.voice.VoiceConnector

/** Giữ các đối tượng dùng chung trong suốt vòng đời tiến trình. */
class AppContainer(context: Context) {
    private val appContext = context.applicationContext

    val authApi: AuthApi = HttpAuthApi(BuildConfig.API_BASE_URL)
    val tokenStore: TokenStore = KeystoreTokenStore(appContext)
    val session = SessionManager(authApi, tokenStore)
    val authRepository: AuthRepository = DefaultAuthRepository(authApi, session)
    val googleSignIn: GoogleSignIn = AndroidGoogleSignIn(appContext, BuildConfig.GOOGLE_WEB_CLIENT_ID)
    val voiceConnector: VoiceConnector = OkHttpVoiceConnector(voiceSocketUrl(BuildConfig.API_BASE_URL))

    fun newAudio(): VoiceAudio = AndroidVoiceAudio(appContext)
}
```

`$PKG/VoicebotApp.kt`:
```kotlin
package com.example.vnculturevoicebot

import android.app.Application

class VoicebotApp : Application() {
    val container: AppContainer by lazy { AppContainer(this) }
}
```

- [ ] **Step 2: Viết `$PKG/ui/auth/AuthNavHost.kt`**

```kotlin
package com.example.vnculturevoicebot.ui.auth

import android.net.Uri
import androidx.compose.runtime.Composable
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import com.example.vnculturevoicebot.AppContainer

private const val ROUTE_LOGIN = "login"
private const val ROUTE_REGISTER = "register"
private const val ROUTE_FORGOT = "forgot"
private const val ROUTE_OTP = "otp/{mode}/{email}?notice={notice}"

fun otpRoute(mode: OtpMode, email: String, notice: String? = null): String =
    "otp/${mode.name}/${Uri.encode(email)}" + (notice?.let { "?notice=${Uri.encode(it)}" } ?: "")

@Composable
fun AuthNavHost(container: AppContainer) {
    val nav = rememberNavController()
    NavHost(navController = nav, startDestination = ROUTE_LOGIN) {
        composable(ROUTE_LOGIN) {
            val vm: LoginViewModel = viewModel(
                factory = viewModelFactory { initializer { LoginViewModel(container.authRepository) } },
            )
            LoginScreen(
                viewModel = vm,
                googleSignIn = container.googleSignIn,
                onRegister = { nav.navigate(ROUTE_REGISTER) },
                onForgot = { nav.navigate(ROUTE_FORGOT) },
                onNeedsVerification = { email -> nav.navigate(otpRoute(OtpMode.VERIFY_EMAIL, email)) },
            )
        }
        composable(ROUTE_REGISTER) {
            val vm: RegisterViewModel = viewModel(
                factory = viewModelFactory { initializer { RegisterViewModel(container.authRepository) } },
            )
            RegisterScreen(
                viewModel = vm,
                onBack = { nav.popBackStack() },
                onOtp = { email, notice -> nav.navigate(otpRoute(OtpMode.VERIFY_EMAIL, email, notice)) },
            )
        }
        composable(ROUTE_FORGOT) {
            val vm: ForgotViewModel = viewModel(
                factory = viewModelFactory { initializer { ForgotViewModel(container.authRepository) } },
            )
            ForgotScreen(
                viewModel = vm,
                onBack = { nav.popBackStack() },
                onReset = { email -> nav.navigate(otpRoute(OtpMode.RESET_PASSWORD, email)) },
            )
        }
        composable(
            route = ROUTE_OTP,
            arguments = listOf(
                navArgument("notice") {
                    type = NavType.StringType
                    nullable = true
                    defaultValue = null
                },
            ),
        ) { entry ->
            val mode = OtpMode.valueOf(entry.arguments?.getString("mode") ?: OtpMode.VERIFY_EMAIL.name)
            val email = entry.arguments?.getString("email").orEmpty()
            val notice = entry.arguments?.getString("notice")
            val vm: OtpViewModel = viewModel(
                factory = viewModelFactory { initializer { OtpViewModel(email, mode, container.authRepository, notice) } },
            )
            OtpScreen(
                viewModel = vm,
                onBack = { nav.popBackStack() },
                onDone = { nav.popBackStack(ROUTE_LOGIN, inclusive = false) },
            )
        }
    }
}
```

- [ ] **Step 3: Ghi đè `$PKG/ui/VoiceScreen.kt`** (thêm menu người dùng và đăng xuất; phần còn lại giữ như Plan 2)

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
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CenterAlignedTopAppBar
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.example.vnculturevoicebot.protocol.Role

@Composable
fun VoiceScreen(viewModel: VoiceViewModel, userName: String, userEmail: String, onLogout: () -> Unit) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val context = LocalContext.current
    val permissionLauncher = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        if (granted) viewModel.start()
    }
    VoiceContent(
        state = state,
        userName = userName,
        userEmail = userEmail,
        onLogout = onLogout,
        onToggle = {
            val granted = ContextCompat.checkSelfPermission(context, Manifest.permission.RECORD_AUDIO) ==
                PackageManager.PERMISSION_GRANTED
            if (state.sessionActive || granted) viewModel.toggle()
            else permissionLauncher.launch(Manifest.permission.RECORD_AUDIO)
        },
    )
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun VoiceContent(state: UiState, userName: String, userEmail: String, onLogout: () -> Unit, onToggle: () -> Unit) {
    var menuOpen by remember { mutableStateOf(false) }
    Scaffold(
        topBar = {
            CenterAlignedTopAppBar(
                title = { Text("Hướng dẫn viên Văn hoá Việt") },
                actions = {
                    IconButton(onClick = { menuOpen = true }) {
                        Icon(Icons.Default.MoreVert, contentDescription = "Menu")
                    }
                    DropdownMenu(expanded = menuOpen, onDismissRequest = { menuOpen = false }) {
                        DropdownMenuItem(
                            text = {
                                Column {
                                    Text(userName, style = MaterialTheme.typography.titleSmall)
                                    Text(userEmail, style = MaterialTheme.typography.bodySmall)
                                }
                            },
                            onClick = {},
                            enabled = false,
                        )
                        HorizontalDivider()
                        DropdownMenuItem(
                            text = { Text("Đăng xuất") },
                            onClick = {
                                menuOpen = false
                                onLogout()
                            },
                        )
                    }
                },
            )
        },
    ) { padding ->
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

- [ ] **Step 4: Viết `$PKG/ui/HomeScreen.kt`**

```kotlin
package com.example.vnculturevoicebot.ui

import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import com.example.vnculturevoicebot.AppContainer
import com.example.vnculturevoicebot.auth.UserDto
import kotlinx.coroutines.launch

@Composable
fun HomeScreen(container: AppContainer, user: UserDto) {
    val scope = rememberCoroutineScope()
    val activity = LocalContext.current.findActivity()
    val viewModel: VoiceViewModel = viewModel(
        key = "voice-${user.id}",
        factory = viewModelFactory {
            initializer { VoiceViewModel(container.voiceConnector, container.newAudio(), container.session) }
        },
    )
    // Rời màn hình (đăng xuất, phiên hết hạn) thì dừng phiên và xoá transcript; xoay màn hình thì giữ nguyên.
    DisposableEffect(user.id) {
        onDispose { if (activity?.isChangingConfigurations != true) viewModel.clear() }
    }
    VoiceScreen(
        viewModel = viewModel,
        userName = user.displayName,
        userEmail = user.email,
        onLogout = {
            viewModel.clear()
            scope.launch { container.authRepository.logout() }
        },
    )
}
```

- [ ] **Step 5: Viết `$PKG/ui/AppRoot.kt`**

```kotlin
package com.example.vnculturevoicebot.ui

import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberCoroutineScope
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.example.vnculturevoicebot.AppContainer
import com.example.vnculturevoicebot.auth.AuthState
import com.example.vnculturevoicebot.ui.auth.AuthNavHost
import com.example.vnculturevoicebot.ui.auth.SplashScreen
import kotlinx.coroutines.launch

/** Chọn nhóm màn hình theo trạng thái đăng nhập. */
@Composable
fun AppRoot(container: AppContainer) {
    val auth by container.session.state.collectAsStateWithLifecycle()
    val scope = rememberCoroutineScope()

    LaunchedEffect(Unit) { container.session.restore() }

    when (val current = auth) {
        AuthState.Restoring -> SplashScreen(message = "Đang tải…", onRetry = null)
        is AuthState.RestoreFailed -> SplashScreen(
            message = current.message,
            onRetry = { scope.launch { container.session.restore() } },
        )
        AuthState.LoggedOut -> AuthNavHost(container)
        is AuthState.LoggedIn -> HomeScreen(container, current.user)
    }
}
```

- [ ] **Step 6: Ghi đè `$PKG/MainActivity.kt`**

```kotlin
package com.example.vnculturevoicebot

import android.os.Bundle
import android.view.WindowManager
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import com.example.vnculturevoicebot.ui.AppRoot
import com.example.vnculturevoicebot.ui.theme.VNCultureVoicebotTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        val container = (application as VoicebotApp).container
        setContent {
            VNCultureVoicebotTheme {
                AppRoot(container)
            }
        }
    }
}
```

- [ ] **Step 7: Sửa `android/app/src/main/AndroidManifest.xml`:** trong thẻ `<application ...>` thêm thuộc tính `android:name=".VoicebotApp"` (ngay dưới dòng `<application`), giữ nguyên các thuộc tính khác.

- [ ] **Step 8: Bỏ các trường BuildConfig cũ.** Trong `android/app/build.gradle.kts` xoá dòng `buildConfigField("String", "APP_TOKEN", ...)` ở `defaultConfig` và hai khối `buildConfigField("String", "BACKEND_URL", ...)` (một ở `debug`, một ở `release`). Rồi xoá dòng `app.token` khỏi `local.properties` **mà không in nội dung file**:

```bash
sed -i '/^app\.token=/d' local.properties
grep -c '^app\.token=' local.properties || true
```

Expected: in `0`.

- [ ] **Step 9: Cập nhật `README.md` ở gốc repo:** thêm mục sau vào cuối file

````markdown
## App Android

Cấu hình trong `android/local.properties` (không commit), tất cả đều tuỳ chọn:

```properties
api.base.url.debug=http://127.0.0.1:8000
api.base.url.release=https://voicebot.sonktx.io.vn
google.web.client.id=<Web client ID của Google OAuth>
```

Bản debug gọi `127.0.0.1:8000`, nên khi thử trên điện thoại thật cần `adb reverse tcp:8000 tcp:8000`.
Khi chạy local với `MAILER=console`, mã OTP nằm trong log backend:
`docker compose -f docker-compose.dev.yml logs backend --no-log-prefix | grep otp_console | tail -1`
````

- [ ] **Step 10: Build và chạy toàn bộ test**

Run: `./gradlew assembleDebug testDebugUnitTest`
Expected: `BUILD SUCCESSFUL`. Tổng hợp số test từ `app/build/test-results/testDebugUnitTest/*.xml` (không được có test thất bại).

- [ ] **Step 11: Commit**

```bash
cd ..
git add android/app/src/main android/app/build.gradle.kts README.md
git status --short | grep -q "local.properties" && echo "STOP: local.properties staged" || true
git commit -m "feat(android): login gate with navigation, session restore, logout menu; drop APP_TOKEN" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 11: Thử trên điện thoại thật (người dùng thao tác)

Backend phải đang chạy: `docker compose -f docker-compose.dev.yml up -d` ở gốc repo, `MAILER=console`.

- [ ] **Step 1: Kết nối điện thoại** (bật Gỡ lỗi USB, cắm cáp) rồi kiểm tra: `"$LOCALAPPDATA/Android/Sdk/platform-tools/adb.exe" devices` phải có một dòng `device`.

- [ ] **Step 2: Chuyển cổng và cài app**

```bash
"$LOCALAPPDATA/Android/Sdk/platform-tools/adb.exe" reverse tcp:8000 tcp:8000
cd android && ./gradlew installDebug
"$LOCALAPPDATA/Android/Sdk/platform-tools/adb.exe" shell am start -n com.example.vnculturevoicebot/.MainActivity
```

- [ ] **Step 3: Checklist** (lấy mã OTP bằng lệnh `grep otp_console` ở README)

| Thao tác | Kỳ vọng |
|---|---|
| Mở app lần đầu | Màn hình Đăng nhập |
| Bấm "Đăng ký", để trống tên rồi bấm Đăng ký | Báo "Tên hiển thị không được để trống…" |
| Đăng ký với email thật dạng `ban@example.com`, mật khẩu ≥ 8 ký tự | Sang màn hình nhập mã, có đếm ngược "Gửi lại mã sau 60s" |
| Nhập mã sai | Báo "Mã xác nhận không đúng." |
| Nhập đúng mã 6 số | Tự gửi khi đủ 6 số, vào thẳng màn hình nói chuyện, menu ⋮ hiện đúng tên và email |
| Bấm Nói, hỏi "Bánh chưng làm vào dịp nào?" | Bot trả lời như Plan 2 (có chip "Đang tra cứu…") |
| Tắt hẳn app rồi mở lại | Vào thẳng màn hình nói chuyện, không phải đăng nhập lại |
| Menu ⋮ → Đăng xuất | Về màn hình Đăng nhập, transcript cũ không còn |
| Đăng nhập sai mật khẩu | Báo "Email hoặc mật khẩu không đúng." |
| Đăng nhập đúng | Vào màn hình nói chuyện |
| Quên mật khẩu → nhập email → mã → mật khẩu mới | Báo "Đã đổi mật khẩu…", đăng nhập được bằng mật khẩu mới |
| Đăng ký email mới rồi thoát giữa chừng, sau đó đăng nhập bằng email đó | Báo cần xác nhận và tự chuyển sang màn hình nhập mã |
| Bật chế độ máy bay rồi mở app (đã đăng nhập trước đó) | Màn hình "Không kết nối được máy chủ" kèm nút Thử lại; tắt chế độ máy bay rồi bấm Thử lại thì vào được |
| Bấm "Đăng nhập với Google" khi chưa cấu hình | Báo "Chưa cấu hình đăng nhập Google cho ứng dụng này." (đây là bình thường cho tới khi bạn tạo Google Client ID) |

Nếu một dòng không đạt, ghi lại dòng đó cùng thông báo trên màn hình để xử lý.

---

## Kết thúc Plan 4

App có đăng nhập đầy đủ và nói chuyện bằng JWT. Hai phần **chưa kiểm chứng với dịch vụ thật**, vì cần việc bên ngoài của bạn:
1. **Resend** (gửi email OTP thật thay cho log).
2. **Đăng nhập Google** (cần Google Client ID và SHA-1 của keystore).

Sau khi các task code xong, Claude sẽ viết hướng dẫn chi tiết từng bước cho hai việc này.
