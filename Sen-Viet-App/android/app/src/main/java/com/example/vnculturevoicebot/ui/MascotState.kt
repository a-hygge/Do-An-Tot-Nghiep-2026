package com.example.vnculturevoicebot.ui

import com.example.vnculturevoicebot.ui.components.MascotPose
import java.text.Normalizer

/** Dáng của Sen Việt trên màn Nói chuyện. Tên trùng với [MascotPose]. */
enum class MascotState { LISTEN, THINK, SPEAK, GREET, HAPPY, SORRY }

fun MascotState.toPose(): MascotPose = MascotPose.valueOf(name)

/**
 * Suy ra dáng từ trạng thái phiên.
 * - lỗi luôn là Ngại ngùng;
 * - `happy` (vừa được cảm ơn/khen) thắng mọi trạng thái còn lại;
 * - `greeting` (mới vào phiên) chỉ đổi dáng Lắng nghe thành Chào;
 * - chờ và đang nối cũng là Chào để mời người dùng nói.
 */
fun mascotStateFor(phase: Phase, greeting: Boolean, happy: Boolean): MascotState = when {
    phase == Phase.ERROR -> MascotState.SORRY
    happy -> MascotState.HAPPY
    phase == Phase.SEARCHING -> MascotState.THINK
    phase == Phase.SPEAKING -> MascotState.SPEAK
    phase == Phase.LISTENING -> if (greeting) MascotState.GREET else MascotState.LISTEN
    else -> MascotState.GREET
}

private val THANKS_KEYWORDS = listOf("cảm ơn", "cám ơn", "thank", "giỏi quá", "hay quá", "tuyệt vời", "tuyệt quá")

/** Lời người dùng có chứa từ cảm ơn hoặc khen (so khớp từ khoá đơn giản, không phân biệt hoa thường). */
fun isThanks(text: String): Boolean {
    val normalized = Normalizer.normalize(text, Normalizer.Form.NFC).lowercase()
    return THANKS_KEYWORDS.any { normalized.contains(it) }
}
