package com.example.vnculturevoicebot.audio

import kotlinx.coroutines.flow.Flow

interface VoiceAudio {
    /** Bắt đầu thu micro (và chuẩn bị phát). Flow phát khung PCM 16-bit mono 16 kHz, khoảng 40 ms mỗi khung. */
    fun captureFrames(): Flow<ByteArray>

    /** Đưa PCM 16-bit mono 24 kHz vào hàng đợi phát. */
    fun play(pcm: ByteArray)

    /** Dừng và xoá ngay âm thanh đang chờ phát (khi bị ngắt lời). */
    fun flushPlayback()

    /** Giải phóng micro, loa và trả chế độ âm thanh về bình thường. */
    fun stop()

    /**
     * Độ lớn (0..1, RMS cửa sổ 40 ms) của âm thanh bot đang được phát, cập nhật mỗi 40 ms khi đang phát;
     * dùng để nhép miệng và vẽ sóng âm. Phát giá trị 0 khi im.
     */
    val outputLevel: Flow<Float>
}
