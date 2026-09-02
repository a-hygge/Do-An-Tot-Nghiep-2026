package com.example.vnculturevoicebot.history

import java.text.SimpleDateFormat
import java.util.Calendar
import java.util.Date
import java.util.Locale
import java.util.TimeZone

data class DayGroup(
    val label: String,
    val items: List<ConversationSummary>,
)

/**
 * Nhóm các cuộc trò chuyện liên tiếp cùng ngày theo múi giờ [zone] (giữ nguyên thứ tự đầu vào).
 * Nhãn là "Hôm nay", "Hôm qua" hoặc "dd/MM/yyyy"; mốc ISO lỗi được xếp vào nhóm cuối "Khác".
 */
fun groupByDay(
    items: List<ConversationSummary>,
    nowMillis: Long = System.currentTimeMillis(),
    zone: TimeZone = TimeZone.getDefault(),
): List<DayGroup> {
    if (items.isEmpty()) return emptyList()

    val todayCal = Calendar.getInstance(zone).apply { timeInMillis = nowMillis }
    val todayYear = todayCal.get(Calendar.YEAR)
    val todayDay = todayCal.get(Calendar.DAY_OF_YEAR)

    val yesterdayCal = (todayCal.clone() as Calendar).apply { add(Calendar.DAY_OF_YEAR, -1) }
    val yesterdayYear = yesterdayCal.get(Calendar.YEAR)
    val yesterdayDay = yesterdayCal.get(Calendar.DAY_OF_YEAR)

    val dateFormatter = SimpleDateFormat("dd/MM/yyyy", Locale.US).apply { timeZone = zone }
    val itemCal = Calendar.getInstance(zone)

    val groups = mutableListOf<DayGroup>()
    var currentLabel: String? = null
    var currentItems = mutableListOf<ConversationSummary>()
    val unparsable = mutableListOf<ConversationSummary>()

    for (item in items) {
        val millis = parseIsoMillis(item.startedAt)
        if (millis == null) {
            unparsable.add(item)
            continue
        }
        itemCal.timeInMillis = millis
        val year = itemCal.get(Calendar.YEAR)
        val day = itemCal.get(Calendar.DAY_OF_YEAR)
        val label = when {
            year == todayYear && day == todayDay -> "Hôm nay"
            year == yesterdayYear && day == yesterdayDay -> "Hôm qua"
            else -> dateFormatter.format(Date(millis))
        }
        if (label != currentLabel) {
            if (currentLabel != null) {
                groups.add(DayGroup(currentLabel, currentItems))
                currentItems = mutableListOf()
            }
            currentLabel = label
        }
        currentItems.add(item)
    }

    if (currentLabel != null && currentItems.isNotEmpty()) {
        groups.add(DayGroup(currentLabel, currentItems))
    }
    if (unparsable.isNotEmpty()) {
        groups.add(DayGroup("Khác", unparsable))
    }

    return groups
}
