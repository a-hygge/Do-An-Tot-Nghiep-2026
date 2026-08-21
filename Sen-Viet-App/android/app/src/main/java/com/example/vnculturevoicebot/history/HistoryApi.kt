package com.example.vnculturevoicebot.history

import com.example.vnculturevoicebot.auth.ApiException
import com.example.vnculturevoicebot.auth.AuthMessages
import com.example.vnculturevoicebot.auth.CODE_BAD_RESPONSE
import com.example.vnculturevoicebot.auth.executeApi
import java.util.concurrent.TimeUnit
import kotlinx.serialization.KSerializer
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.Json
import okhttp3.HttpUrl
import okhttp3.HttpUrl.Companion.toHttpUrl
import okhttp3.OkHttpClient
import okhttp3.Request

interface HistoryApi {
    suspend fun list(accessToken: String, limit: Int, before: String?): List<ConversationSummary>
    suspend fun detail(accessToken: String, id: String): ConversationDetail
    suspend fun delete(accessToken: String, id: String)
}

class HttpHistoryApi(
    baseUrl: String,
    private val client: OkHttpClient = OkHttpClient.Builder().callTimeout(20, TimeUnit.SECONDS).build(),
) : HistoryApi {

    private val base = baseUrl.trimEnd('/')
    private val json = Json { ignoreUnknownKeys = true }

    override suspend fun list(accessToken: String, limit: Int, before: String?): List<ConversationSummary> {
        val url = urlOf("conversations").newBuilder()
            .addQueryParameter("limit", limit.toString())
            .apply { if (before != null) addQueryParameter("before", before) }
            .build()
        val text = client.executeApi(authorized(url, accessToken).get().build(), json)
        return decode(ConversationList.serializer(), text).conversations
    }

    override suspend fun detail(accessToken: String, id: String): ConversationDetail {
        val text = client.executeApi(authorized(urlOf("conversations", id), accessToken).get().build(), json)
        return decode(ConversationDetail.serializer(), text)
    }

    override suspend fun delete(accessToken: String, id: String) {
        client.executeApi(authorized(urlOf("conversations", id), accessToken).delete().build(), json)
    }

    private fun urlOf(vararg segments: String): HttpUrl =
        base.toHttpUrl().newBuilder().apply { segments.forEach { addPathSegment(it) } }.build()

    private fun authorized(url: HttpUrl, accessToken: String): Request.Builder =
        Request.Builder().url(url).header("Authorization", "Bearer $accessToken")

    private fun <T> decode(serializer: KSerializer<T>, text: String): T = try {
        json.decodeFromString(serializer, text)
    } catch (e: SerializationException) {
        throw ApiException(CODE_BAD_RESPONSE, AuthMessages.GENERIC)
    }
}
