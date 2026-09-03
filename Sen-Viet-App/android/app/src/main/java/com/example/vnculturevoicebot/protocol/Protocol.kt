package com.example.vnculturevoicebot.protocol

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.booleanOrNull
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.put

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

    /** Tin nhắn hỏi bằng chữ (chip gợi ý): `{"type":"text","text":"..."}`. */
    fun textMessage(text: String): String = buildJsonObject {
        put("type", "text")
        put("text", text)
    }.toString()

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
