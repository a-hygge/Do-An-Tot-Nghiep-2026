package com.example.vnculturevoicebot.ui.components

import java.util.Calendar

/** Phạm vi năm sinh cho bánh xe chọn: từ 1930 đến (năm hiện tại − 5), khớp với backend. */
object BirthYearRange {
    const val MIN_YEAR = 1930
    const val MIN_AGE = 5
    private const val PREFERRED_DEFAULT = 2000

    fun currentYear(): Int = Calendar.getInstance().get(Calendar.YEAR)

    fun maxYear(currentYear: Int): Int = currentYear - MIN_AGE

    fun years(currentYear: Int): List<Int> = (MIN_YEAR..maxYear(currentYear)).toList()

    fun defaultYear(currentYear: Int): Int = PREFERRED_DEFAULT.coerceIn(MIN_YEAR, maxYear(currentYear))

    fun indexOf(year: Int, currentYear: Int): Int = year.coerceIn(MIN_YEAR, maxYear(currentYear)) - MIN_YEAR

    fun yearAt(index: Int, currentYear: Int): Int = (MIN_YEAR + index).coerceIn(MIN_YEAR, maxYear(currentYear))
}
