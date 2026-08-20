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
