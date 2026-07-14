package com.example.vnculturevoicebot

import android.content.Context
import com.example.vnculturevoicebot.audio.AndroidVoiceAudio
import com.example.vnculturevoicebot.audio.VoiceAudio
import com.example.vnculturevoicebot.auth.AndroidGoogleSignIn
import com.example.vnculturevoicebot.auth.AuthApi
import com.example.vnculturevoicebot.auth.AuthRepository
import com.example.vnculturevoicebot.auth.DefaultAuthRepository
import com.example.vnculturevoicebot.auth.GoogleSignIn
import com.example.vnculturevoicebot.auth.HttpAuthApi
import com.example.vnculturevoicebot.auth.KeystoreTokenStore
import com.example.vnculturevoicebot.auth.SessionManager
import com.example.vnculturevoicebot.auth.TokenStore
import com.example.vnculturevoicebot.history.DefaultHistoryRepository
import com.example.vnculturevoicebot.history.HistoryApi
import com.example.vnculturevoicebot.history.HistoryRepository
import com.example.vnculturevoicebot.history.HttpHistoryApi
import com.example.vnculturevoicebot.voice.OkHttpVoiceConnector
import com.example.vnculturevoicebot.voice.VoiceConnector

/** Giữ các đối tượng dùng chung trong suốt vòng đời tiến trình. */
class AppContainer(context: Context) {
    private val appContext = context.applicationContext

    val authApi: AuthApi = HttpAuthApi(BuildConfig.API_BASE_URL)
    val tokenStore: TokenStore = KeystoreTokenStore(appContext)
    val session = SessionManager(authApi, tokenStore)
    val authRepository: AuthRepository = DefaultAuthRepository(authApi, session)
    val historyApi: HistoryApi = HttpHistoryApi(BuildConfig.API_BASE_URL)
    val historyRepository: HistoryRepository = DefaultHistoryRepository(historyApi, session)
    val googleSignIn: GoogleSignIn = AndroidGoogleSignIn(appContext, BuildConfig.GOOGLE_WEB_CLIENT_ID)
    val voiceConnector: VoiceConnector = OkHttpVoiceConnector(voiceSocketUrl(BuildConfig.API_BASE_URL))

    fun newAudio(): VoiceAudio = AndroidVoiceAudio(appContext)
}
