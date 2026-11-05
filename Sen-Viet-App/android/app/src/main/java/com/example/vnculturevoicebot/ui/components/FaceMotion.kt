package com.example.vnculturevoicebot.ui.components

import kotlin.math.max

/** Bốn mức mở miệng, khớp bốn mảnh `mascot_mouth_*`. */
enum class MouthShape { CLOSED, SMALL, OPEN, WIDE }

/**
 * Đổi độ lớn giọng (RMS cửa sổ 40 ms, 0..1) thành mức mở miệng.
 * Ngưỡng chọn từ số đo giọng Live: phân vị 25/50/75 là 0,056 / 0,157 / 0,221.
 * Chỉnh ở đây nếu miệng trông mở quá nhiều hoặc quá ít.
 */
fun mouthShapeFor(level: Float): MouthShape = when {
    level < 0.03f -> MouthShape.CLOSED
    level < 0.10f -> MouthShape.SMALL
    level < 0.22f -> MouthShape.OPEN
    else -> MouthShape.WIDE
}

/** Làm mượt: mở ngay khi to lên, khép dần khi nhỏ đi (`decay` mỗi lần gọi). */
class MouthSmoother(private val decay: Float = 0.6f) {
    private var value = 0f

    fun next(level: Float): Float {
        value = max(level, value * decay)
        return value
    }

    fun reset() {
        value = 0f
    }
}

/** Sau khoảng im này (ms) mà không có mức mới thì khép miệng và hạ sóng âm. */
const val LEVEL_SILENCE_MS = 160L

const val BLINK_DURATION_MS = 140L

/** Khoảng chờ tới lần chớp kế tiếp: 3–5 giây. `random` thuộc 0..1. */
fun blinkDelayMs(random: Float): Long = 3_000L + (random.coerceIn(0f, 1f) * 2_000f).toLong()

/** Dáng Chào và Vui mừng đã nhắm mắt sẵn, không cần chớp. */
fun MascotPose.canBlink(): Boolean = when (this) {
    MascotPose.LISTEN, MascotPose.THINK, MascotPose.SPEAK, MascotPose.SORRY -> true
    MascotPose.GREET, MascotPose.HAPPY -> false
}

/** Hình chữ nhật theo điểm ảnh của ảnh dáng (675 x 1097). */
data class FaceRect(val left: Int, val top: Int, val right: Int, val bottom: Int) {
    val width: Int get() = right - left
    val height: Int get() = bottom - top
    val leftFraction: Float get() = left.toFloat() / FaceMap.POSE_WIDTH_PX
    val topFraction: Float get() = top.toFloat() / FaceMap.POSE_HEIGHT_PX
    val widthFraction: Float get() = width.toFloat() / FaceMap.POSE_WIDTH_PX
    val heightFraction: Float get() = height.toFloat() / FaceMap.POSE_HEIGHT_PX
}

/**
 * Vị trí mảnh ghép trên ảnh dáng. Phải khớp `tools/mascot/make_face_patches.py`
 * (sáu dáng cùng một mẫu đầu nên mắt, miệng nằm cùng toạ độ ở mọi dáng).
 */
object FaceMap {
    const val POSE_WIDTH_PX = 675
    const val POSE_HEIGHT_PX = 1097

    val EYE_LEFT = FaceRect(195, 303, 305, 386)
    val EYE_RIGHT = FaceRect(380, 303, 482, 386)
    val MOUTH = FaceRect(288, 396, 388, 458)
}
