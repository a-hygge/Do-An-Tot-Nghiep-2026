package com.example.vnculturevoicebot.history

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class ConversationSummary(
    val id: String,
    val title: String? = null,
    @SerialName("started_at") val startedAt: String,
    @SerialName("ended_at") val endedAt: String? = null,
)

@Serializable
internal data class ConversationList(val conversations: List<ConversationSummary>)

@Serializable
data class HistoryMessage(
    val role: String,
    val text: String,
    @SerialName("created_at") val createdAt: String,
)

@Serializable
data class ConversationDetail(
    val id: String,
    val title: String? = null,
    @SerialName("started_at") val startedAt: String,
    val messages: List<HistoryMessage>,
)
