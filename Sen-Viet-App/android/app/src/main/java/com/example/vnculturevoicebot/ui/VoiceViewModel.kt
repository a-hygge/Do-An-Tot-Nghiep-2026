package com.example.vnculturevoicebot.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.vnculturevoicebot.audio.VoiceAudio
import com.example.vnculturevoicebot.auth.AccessTokenProvider
import com.example.vnculturevoicebot.auth.ApiException
import com.example.vnculturevoicebot.auth.CODE_NETWORK
import com.example.vnculturevoicebot.protocol.Protocol
import com.example.vnculturevoicebot.protocol.Role
import com.example.vnculturevoicebot.protocol.ServerEvent
import com.example.vnculturevoicebot.voice.SocketEvent
import com.example.vnculturevoicebot.voice.VoiceConnection
import com.example.vnculturevoicebot.voice.VoiceConnector
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

enum class Phase { IDLE, CONNECTING, LISTENING, SEARCHING, SPEAKING, ERROR }

data class ChatMessage(val id: Long, val role: Role, val text: String, val final: Boolean)

data class UiState(
    val phase: Phase = Phase.IDLE,
    val messages: List<ChatMessage> = emptyList(),
    val error: String? = null,
    /** Vài giây đầu của phiên: cô chào. */
    val greeting: Boolean = false,
    /** Vài giây sau khi người dùng cảm ơn hoặc khen: cô vui mừng. */
    val happy: Boolean = false,
) {
    val sessionActive: Boolean
        get() = phase == Phase.CONNECTING || phase == Phase.LISTENING ||
            phase == Phase.SEARCHING || phase == Phase.SPEAKING

    val mascot: MascotState
        get() = mascotStateFor(phase, greeting, happy)
}

class VoiceViewModel(
    private val connector: VoiceConnector,
    private val audio: VoiceAudio,
    private val tokens: AccessTokenProvider,
) : ViewModel() {

    private val _state = MutableStateFlow(UiState())
    val state: StateFlow<UiState> = _state.asStateFlow()

    /** Độ lớn giọng bot đang phát, cho nhép miệng và sóng âm (không đưa vào [UiState] để khỏi vẽ lại cả màn). */
    val outputLevel: Flow<Float> get() = audio.outputLevel

    private var connection: VoiceConnection? = null
    private var sessionJob: Job? = null
    private var captureJob: Job? = null
    private var nextId = 0L
    private var authRetried = false
    private var greetingJob: Job? = null
    private var happyJob: Job? = null
    private var greetedThisSession = false
    private var pendingAsk: String? = null

    fun toggle() {
        if (_state.value.sessionActive) stop() else start()
    }

    fun start() {
        if (_state.value.sessionActive) return
        authRetried = false
        greetedThisSession = false
        _state.update { it.copy(phase = Phase.CONNECTING, error = null) }
        launchSession(forceRefresh = false)
    }

    fun stop() {
        connection?.sendStop()
        teardown()
        _state.update {
            it.copy(phase = Phase.IDLE, messages = finalized(it.messages), greeting = false, happy = false)
        }
    }

    /** Dừng phiên và xoá transcript (dùng khi đăng xuất). */
    fun clear() {
        stop()
        _state.value = UiState()
    }

    /**
     * Hỏi bằng chữ (chip gợi ý). Đang trong phiên: gửi ngay (nếu cô đang nói thì dừng tiếng cũ trước).
     * Chưa có phiên: mở phiên và gửi khi server báo "listening" lần đầu.
     */
    fun ask(text: String) {
        val question = text.trim()
        if (question.isEmpty()) return
        val conn = connection
        val phase = _state.value.phase
        if (conn != null && (phase == Phase.LISTENING || phase == Phase.SEARCHING || phase == Phase.SPEAKING)) {
            if (phase == Phase.SPEAKING) audio.flushPlayback()
            conn.sendText(question)
            return
        }
        pendingAsk = question
        if (!_state.value.sessionActive) start()
    }

    private fun launchSession(forceRefresh: Boolean) {
        sessionJob = viewModelScope.launch {
            val token = try {
                tokens.accessToken(forceRefresh)
            } catch (e: ApiException) {
                fail(if (e.code == CODE_NETWORK) MSG_CONNECT_FAILED else MSG_UNAUTHORIZED)
                return@launch
            }
            val conn = connector.connect(token).also { connection = it }
            conn.events.collect { handle(it, conn) }
        }
    }

    private fun handle(event: SocketEvent, conn: VoiceConnection) {
        when (event) {
            SocketEvent.Opened -> startCapture(conn)
            is SocketEvent.Audio -> audio.play(event.pcm)
            is SocketEvent.Server -> onServerEvent(event.event)
            is SocketEvent.Closed -> onClosed(event.code)
            is SocketEvent.Failure -> fail(MSG_CONNECT_FAILED)
        }
    }

    private fun onClosed(code: Int) {
        when (code) {
            Protocol.CLOSE_UNAUTHORIZED -> {
                if (authRetried) {
                    fail(MSG_UNAUTHORIZED)
                } else {
                    // Access token bị từ chối: làm mới rồi nối lại đúng một lần.
                    authRetried = true
                    dropConnection()
                    launchSession(forceRefresh = true)
                }
            }
            Protocol.CLOSE_BUSY -> fail(MSG_BUSY)
            else -> fail(MSG_CLOSED)
        }
    }

    private fun startCapture(conn: VoiceConnection) {
        captureJob = viewModelScope.launch {
            try {
                audio.captureFrames().collect { conn.sendAudio(it) }
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                fail(e.message ?: MSG_MIC_FAILED)
            }
        }
    }

    private fun onServerEvent(event: ServerEvent) {
        when (event) {
            is ServerEvent.Transcript -> addTranscript(event)
            is ServerEvent.State -> when (event.value) {
                "listening" -> {
                    _state.update { it.copy(phase = Phase.LISTENING, messages = finalized(it.messages)) }
                    if (!greetedThisSession) {
                        greetedThisSession = true
                        showGreeting()
                    }
                    pendingAsk?.let { question ->
                        pendingAsk = null
                        connection?.sendText(question)
                    }
                }
                "searching" -> _state.update { it.copy(phase = Phase.SEARCHING) }
                "speaking" -> _state.update { it.copy(phase = Phase.SPEAKING) }
            }
            ServerEvent.Interrupted -> {
                audio.flushPlayback()
                _state.update { it.copy(phase = Phase.LISTENING, messages = finalized(it.messages)) }
            }
            is ServerEvent.Error -> fail(event.message.ifBlank { event.code })
            is ServerEvent.Unknown -> Unit
        }
    }

    private fun addTranscript(event: ServerEvent.Transcript) {
        if (event.role == Role.USER && isThanks(event.text)) showHappy()
        _state.update { s ->
            val last = s.messages.lastOrNull()
            val messages = if (last != null && last.role == event.role && !last.final) {
                s.messages.dropLast(1) + last.copy(text = last.text + event.text, final = event.final)
            } else {
                s.messages + ChatMessage(nextId++, event.role, event.text, event.final)
            }
            s.copy(messages = messages)
        }
    }

    private fun showGreeting() {
        greetingJob?.cancel()
        _state.update { it.copy(greeting = true) }
        greetingJob = viewModelScope.launch {
            delay(MASCOT_MOMENT_MS)
            _state.update { it.copy(greeting = false) }
        }
    }

    private fun showHappy() {
        happyJob?.cancel()
        _state.update { it.copy(happy = true) }
        happyJob = viewModelScope.launch {
            delay(MASCOT_MOMENT_MS)
            _state.update { it.copy(happy = false) }
        }
    }

    private fun fail(message: String) {
        teardown()
        _state.update {
            it.copy(
                phase = Phase.ERROR,
                error = message,
                messages = finalized(it.messages),
                greeting = false,
                happy = false,
            )
        }
    }

    /** Đóng kết nối và âm thanh hiện tại nhưng giữ job phiên (dùng khi nối lại). */
    private fun dropConnection() {
        captureJob?.cancel()
        captureJob = null
        audio.stop()
        connection?.close()
        connection = null
    }

    private fun teardown() {
        greetingJob?.cancel()
        greetingJob = null
        happyJob?.cancel()
        happyJob = null
        pendingAsk = null
        dropConnection()
        val job = sessionJob
        sessionJob = null
        job?.cancel()
    }

    private fun finalized(messages: List<ChatMessage>) =
        messages.map { if (it.final) it else it.copy(final = true) }

    override fun onCleared() {
        teardown()
    }

    companion object {
        const val MASCOT_MOMENT_MS = 2_000L
        const val MSG_CONNECT_FAILED = "Không kết nối được máy chủ. Kiểm tra mạng rồi thử lại."
        const val MSG_UNAUTHORIZED = "Phiên đăng nhập đã hết hạn. Hãy đăng nhập lại."
        const val MSG_BUSY = "Máy chủ đang bận, vui lòng thử lại sau."
        const val MSG_CLOSED = "Phiên đã kết thúc. Hãy bấm Thử lại."
        const val MSG_MIC_FAILED = "Không mở được micro."
    }
}
