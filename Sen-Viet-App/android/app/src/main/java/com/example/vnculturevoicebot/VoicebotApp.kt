package com.example.vnculturevoicebot

import android.app.Application

class VoicebotApp : Application() {
    val container: AppContainer by lazy { AppContainer(this) }
}
