package com.example.vnculturevoicebot

import android.os.Bundle
import android.view.WindowManager
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import com.example.vnculturevoicebot.ui.AppRoot
import com.example.vnculturevoicebot.ui.theme.VNCultureVoicebotTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        val container = (application as VoicebotApp).container
        setContent {
            VNCultureVoicebotTheme {
                AppRoot(container)
            }
        }
    }
}
