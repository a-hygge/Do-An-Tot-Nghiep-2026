package com.example.vnculturevoicebot

/** http://host:port → ws://host:port/ws/voice, https://… → wss://… */
fun voiceSocketUrl(apiBaseUrl: String): String =
    apiBaseUrl.trimEnd('/').replaceFirst("http", "ws") + "/ws/voice"
