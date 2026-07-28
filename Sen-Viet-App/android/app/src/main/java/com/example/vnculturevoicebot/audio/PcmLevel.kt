package com.example.vnculturevoicebot.audio

import kotlin.math.sqrt

object PcmLevel {
    /**
     * RMS của PCM 16-bit little-endian mono, chuẩn hoá về 0..1 (1 = biên độ tối đa).
     * Byte lẻ ở cuối bị bỏ qua. `offset` và `length` tính theo byte.
     */
    fun rms(pcm: ByteArray, offset: Int = 0, length: Int = pcm.size - offset): Float {
        val samples = length.coerceAtMost(pcm.size - offset) / 2
        if (samples <= 0) return 0f
        var sumSquares = 0.0
        for (i in 0 until samples) {
            val index = offset + i * 2
            val sample = (pcm[index].toInt() and 0xFF) or (pcm[index + 1].toInt() shl 8)
            val normalized = sample / 32768.0
            sumSquares += normalized * normalized
        }
        return sqrt(sumSquares / samples).toFloat()
    }
}
