package com.example.vnculturevoicebot.history

import com.example.vnculturevoicebot.protocol.Role
import com.example.vnculturevoicebot.ui.ChatMessage
import java.text.ParseException
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.TimeZone

const val UNTITLED = "Cuộc trò chuyện"

/** Phân tích mốc ISO-8601 theo UTC (dạng `yyyy-MM-dd'T'HH:mm:ss...`) thành mili-giây; lỗi thì trả `null`. */
fun parseIsoMillis(iso: String): Long? {
    if (iso.length < 19) return null
    val parser = SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss", Locale.US).apply {
        timeZone = TimeZone.getTimeZone("UTC")
        isLenient = false
    }
    return try {
        parser.parse(iso.take(19))?.time
    } catch (_: ParseException) {
        null
    }
}

/** `iso` luôn theo UTC (backend chuẩn hoá). Trả về "HH:mm dd/MM/yyyy" theo múi giờ `zone`; không đọc được thì trả nguyên chuỗi. */
fun formatStartedAt(iso: String, zone: TimeZone = TimeZone.getDefault()): String {
    val millis = parseIsoMillis(iso) ?: return iso
    return SimpleDateFormat("HH:mm dd/MM/yyyy", Locale.US).apply { timeZone = zone }.format(Date(millis))
}

/** Chuyển tin nhắn đã lưu thành `ChatMessage` để dùng lại bong bóng chat của màn nói chuyện. */
fun ConversationDetail.toChatMessages(): List<ChatMessage> = messages.mapIndexed { index, message ->
    ChatMessage(index.toLong(), if (message.role == "user") Role.USER else Role.BOT, message.text, final = true)
}
