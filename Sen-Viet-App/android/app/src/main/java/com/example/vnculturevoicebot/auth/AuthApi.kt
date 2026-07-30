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
    suspend fun register(email: String, password: String, displayName: String, birthYear: Int, gender: String)
    suspend fun verifyEmail(email: String, code: String): TokenResponse
    suspend fun resendOtp(email: String, purpose: String)
    suspend fun login(email: String, password: String): TokenResponse
    suspend fun refresh(refreshToken: String): TokenResponse
    suspend fun logout(refreshToken: String)
    suspend fun forgotPassword(email: String)
    suspend fun resetPassword(email: String, code: String, newPassword: String)
    suspend fun google(idToken: String): TokenResponse
    suspend fun updateProfile(accessToken: String, birthYear: Int, gender: String): UserDto
}

class HttpAuthApi(
    baseUrl: String,
    private val client: OkHttpClient = OkHttpClient.Builder().callTimeout(20, TimeUnit.SECONDS).build(),
) : AuthApi {

    private val base = baseUrl.trimEnd('/')
    private val json = Json { ignoreUnknownKeys = true }
    private val jsonType = "application/json; charset=utf-8".toMediaType()

    override suspend fun register(email: String, password: String, displayName: String, birthYear: Int, gender: String) {
        post(
            "/auth/register",
            buildJsonObject {
                put("email", email)
                put("password", password)
                put("display_name", displayName)
                put("birth_year", birthYear)
                put("gender", gender)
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

    override suspend fun updateProfile(accessToken: String, birthYear: Int, gender: String): UserDto {
        val body = buildJsonObject {
            put("birth_year", birthYear)
            put("gender", gender)
        }
        val request = Request.Builder()
            .url(base + "/me/profile")
            .header("Authorization", "Bearer $accessToken")
            .patch(body.toString().toRequestBody(jsonType))
            .build()
        val text = client.executeApi(request, json)
        return try {
            json.decodeFromString(UserDto.serializer(), text)
        } catch (e: SerializationException) {
            throw ApiException(CODE_BAD_RESPONSE, AuthMessages.GENERIC)
        }
    }

    private fun tokens(text: String): TokenResponse = try {
        json.decodeFromString(TokenResponse.serializer(), text)
    } catch (e: SerializationException) {
        throw ApiException(CODE_BAD_RESPONSE, AuthMessages.GENERIC)
    }

    private suspend fun post(path: String, body: JsonObject): String {
        val request = Request.Builder()
            .url(base + path)
            .post(body.toString().toRequestBody(jsonType))
            .build()
        return client.executeApi(request, json)
    }
}

/** Chạy một lời gọi HTTP và trả thân phản hồi. HTTP lỗi → ApiException theo khuôn lỗi của server; mất mạng → CODE_NETWORK. */
internal suspend fun OkHttpClient.executeApi(request: Request, json: Json): String = withContext(Dispatchers.IO) {
    try {
        newCall(request).execute().use { response ->
            val text = response.body?.string().orEmpty()
            if (!response.isSuccessful) throw parseApiError(json, response.code, text, response.header("Retry-After"))
            text
        }
    } catch (e: IOException) {
        throw ApiException(CODE_NETWORK, AuthMessages.NETWORK)
    }
}

internal fun parseApiError(json: Json, status: Int, text: String, retryAfterHeader: String?): ApiException {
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
