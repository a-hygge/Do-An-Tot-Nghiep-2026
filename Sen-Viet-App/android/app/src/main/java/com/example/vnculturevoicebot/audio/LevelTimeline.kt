package com.example.vnculturevoicebot.audio

/**
 * Xếp độ lớn giọng bot theo cửa sổ [windowMs] lên "đồng hồ phát lại" để miệng nhép đúng lúc nghe thấy.
 *
 * Live gửi mỗi đoạn dài hàng trăm mili giây và gửi nhanh hơn thời gian thực, nên mỗi đoạn được cắt thành
 * các cửa sổ nhỏ; cửa sổ đầu của đoạn mới bắt đầu ngay khi đoạn trước phát xong (hoặc ngay khi đoạn đến nếu
 * đang im). `levelAt` trả mức của cửa sổ đang phát tại thời điểm hỏi.
 */
class LevelTimeline(
    private val windowMs: Int = 40,
    private val sampleRate: Int = 24_000,
) {
    private class Window(val startMs: Long, val level: Float)

    private val windows = ArrayDeque<Window>()
    private var endMs = 0L

    @Synchronized
    fun onChunk(nowMs: Long, pcm: ByteArray) {
        val bytesPerWindow = sampleRate * windowMs / 1000 * 2
        var start = maxOf(nowMs, endMs)
        var offset = 0
        while (offset < pcm.size) {
            val length = minOf(bytesPerWindow, pcm.size - offset)
            windows.addLast(Window(start, PcmLevel.rms(pcm, offset, length)))
            start += windowMs
            offset += length
        }
        endMs = start
    }

    @Synchronized
    fun levelAt(nowMs: Long): Float {
        while (windows.size > 1 && windows[1].startMs <= nowMs) windows.removeFirst()
        val current = windows.firstOrNull() ?: return 0f
        return if (nowMs >= current.startMs && nowMs < current.startMs + windowMs) current.level else 0f
    }

    @Synchronized
    fun reset() {
        windows.clear()
        endMs = 0L
    }
}
