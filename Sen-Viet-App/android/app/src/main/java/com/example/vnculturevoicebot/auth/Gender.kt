package com.example.vnculturevoicebot.auth

enum class Gender(val wire: String, val label: String) {
    MALE("male", "Nam"),
    FEMALE("female", "Nữ"),
    UNDISCLOSED("undisclosed", "Không muốn nói");

    companion object {
        fun fromWire(value: String?): Gender? = entries.firstOrNull { it.wire == value }
    }
}
