package com.example.vnculturevoicebot.auth

/** Nơi lưu refresh token giữa các lần mở app. */
interface TokenStore {
    fun load(): String?
    fun save(refreshToken: String)
    fun clear()
}
