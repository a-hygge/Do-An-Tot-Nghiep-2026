package com.example.vnculturevoicebot.audio

import android.annotation.SuppressLint
import android.content.Context
import android.media.AudioAttributes
import android.media.AudioDeviceInfo
import android.media.AudioFormat
import android.media.AudioManager
import android.media.AudioRecord
import android.media.AudioTrack
import android.media.MediaRecorder
import android.media.audiofx.AcousticEchoCanceler
import android.media.audiofx.AudioEffect
import android.media.audiofx.NoiseSuppressor
import android.os.Build
import android.os.SystemClock
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.channels.BufferOverflow
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.flowOn
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch

class AndroidVoiceAudio(context: Context) : VoiceAudio {

    private val audioManager = context.getSystemService(AudioManager::class.java)
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private val effects = mutableListOf<AudioEffect>()

    @Volatile private var track: AudioTrack? = null
    @Volatile private var playbackQueue = Channel<ByteArray>(Channel.UNLIMITED)
    private var playbackJob: Job? = null
    private val timeline = LevelTimeline()
    private val levels = MutableSharedFlow<Float>(extraBufferCapacity = 16, onBufferOverflow = BufferOverflow.DROP_OLDEST)
    private var levelJob: Job? = null

    override val outputLevel: Flow<Float> = levels

    // Quyền RECORD_AUDIO được xin ở VoiceScreen trước khi bắt đầu phiên.
    @SuppressLint("MissingPermission")
    override fun captureFrames(): Flow<ByteArray> = flow {
        enterCommunicationMode()
        val minBuffer = AudioRecord.getMinBufferSize(IN_RATE, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT)
        val record = AudioRecord(
            MediaRecorder.AudioSource.VOICE_COMMUNICATION,
            IN_RATE,
            AudioFormat.CHANNEL_IN_MONO,
            AudioFormat.ENCODING_PCM_16BIT,
            maxOf(minBuffer, FRAME_BYTES * 4),
        )
        check(record.state == AudioRecord.STATE_INITIALIZED) { "Không mở được micro" }
        attachEffects(record.audioSessionId)
        startPlayback(record.audioSessionId)
        record.startRecording()
        try {
            val buffer = ByteArray(FRAME_BYTES)
            while (currentCoroutineContext().isActive) {
                val read = record.read(buffer, 0, buffer.size)
                if (read > 0) emit(buffer.copyOf(read))
                else if (read < 0) error("Lỗi đọc micro: $read")
            }
        } finally {
            runCatching { record.stop() }
            record.release()
        }
    }.flowOn(Dispatchers.IO)

    override fun play(pcm: ByteArray) {
        timeline.onChunk(SystemClock.elapsedRealtime(), pcm)
        playbackQueue.trySend(pcm)
    }

    override fun flushPlayback() {
        timeline.reset()
        while (playbackQueue.tryReceive().isSuccess) Unit
        track?.let {
            runCatching {
                it.pause()
                it.flush()
                it.play()
            }
        }
    }

    override fun stop() {
        levelJob?.cancel()
        levelJob = null
        timeline.reset()
        levels.tryEmit(0f)
        playbackQueue.close()
        track?.let {
            runCatching {
                it.pause()
                it.flush()
            }
        }
        playbackJob?.cancel()
        playbackJob = null
        track = null
        effects.forEach { it.release() }
        effects.clear()
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            audioManager.clearCommunicationDevice()
        } else {
            @Suppress("DEPRECATION")
            audioManager.isSpeakerphoneOn = false
        }
        audioManager.mode = AudioManager.MODE_NORMAL
    }

    private fun enterCommunicationMode() {
        audioManager.mode = AudioManager.MODE_IN_COMMUNICATION
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            val devices = audioManager.availableCommunicationDevices
            val preferred = PREFERRED_OUTPUTS.firstNotNullOfOrNull { type -> devices.firstOrNull { it.type == type } }
            preferred?.let { audioManager.setCommunicationDevice(it) }
        } else {
            @Suppress("DEPRECATION")
            audioManager.isSpeakerphoneOn = !audioManager.isWiredHeadsetOn
        }
    }

    private fun attachEffects(sessionId: Int) {
        if (AcousticEchoCanceler.isAvailable()) {
            AcousticEchoCanceler.create(sessionId)?.let { it.enabled = true; effects += it }
        }
        if (NoiseSuppressor.isAvailable()) {
            NoiseSuppressor.create(sessionId)?.let { it.enabled = true; effects += it }
        }
    }

    private fun startPlayback(sessionId: Int) {
        val minBuffer = AudioTrack.getMinBufferSize(OUT_RATE, AudioFormat.CHANNEL_OUT_MONO, AudioFormat.ENCODING_PCM_16BIT)
        val newTrack = AudioTrack.Builder()
            .setAudioAttributes(
                AudioAttributes.Builder()
                    .setUsage(AudioAttributes.USAGE_VOICE_COMMUNICATION)
                    .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
                    .build()
            )
            .setAudioFormat(
                AudioFormat.Builder()
                    .setSampleRate(OUT_RATE)
                    .setChannelMask(AudioFormat.CHANNEL_OUT_MONO)
                    .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                    .build()
            )
            .setTransferMode(AudioTrack.MODE_STREAM)
            .setBufferSizeInBytes(minBuffer * 2)
            .setSessionId(sessionId) // cùng session với AudioRecord → AEC có tín hiệu tham chiếu
            .build()
        newTrack.play()
        track = newTrack
        val queue = Channel<ByteArray>(Channel.UNLIMITED)
        playbackQueue = queue
        levelJob?.cancel()
        levelJob = scope.launch {
            while (isActive) {
                levels.tryEmit(timeline.levelAt(SystemClock.elapsedRealtime() - OUTPUT_LATENCY_MS))
                delay(LEVEL_TICK_MS)
            }
        }
        playbackJob = scope.launch(start = CoroutineStart.ATOMIC) {
            try {
                for (chunk in queue) {
                    try {
                        newTrack.write(chunk, 0, chunk.size)
                    } catch (_: IllegalStateException) {
                        break
                    }
                }
            } finally {
                runCatching { newTrack.stop() }
                runCatching { newTrack.release() }
            }
        }
    }

    private companion object {
        const val IN_RATE = 16_000
        const val OUT_RATE = 24_000
        const val FRAME_BYTES = 1_280 // 40 ms × 16 kHz × 2 byte
        val PREFERRED_OUTPUTS = listOf(
            AudioDeviceInfo.TYPE_WIRED_HEADSET,
            AudioDeviceInfo.TYPE_USB_HEADSET,
            AudioDeviceInfo.TYPE_BLUETOOTH_SCO,
            AudioDeviceInfo.TYPE_BUILTIN_SPEAKER,
        )
        /** Độ trễ từ lúc xếp hàng tới lúc loa phát ra tiếng; chỉnh khi miệng nhép lệch so với giọng. */
        const val OUTPUT_LATENCY_MS = 120L
        const val LEVEL_TICK_MS = 40L
    }
}
