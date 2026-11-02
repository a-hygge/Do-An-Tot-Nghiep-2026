package com.example.vnculturevoicebot.ui.components

data class AvatarSize(val width: Float, val height: Float)

/** Tính cỡ nhân vật trên sân khấu. Hàm thuần để test, đơn vị tuỳ ý (px hoặc dp). */
object AvatarLayout {
    /** Rộng / cao của mọi ảnh dáng (675 x 1097). */
    const val POSE_ASPECT = 675f / 1097f

    /** Người dùng chọn "to hơn một chút": nhân vật chiếm 78% chiều rộng. */
    const val TARGET_WIDTH_FRACTION = 0.78f

    /**
     * Ưu tiên 78% chiều rộng; nếu cao quá vùng cho phép thì co theo chiều cao
     * để nón lá luôn nằm trọn khung.
     */
    fun size(availableWidth: Float, availableHeight: Float): AvatarSize {
        val byWidth = availableWidth * TARGET_WIDTH_FRACTION
        val heightFromWidth = byWidth / POSE_ASPECT
        return if (heightFromWidth <= availableHeight) {
            AvatarSize(byWidth, heightFromWidth)
        } else {
            AvatarSize(availableHeight * POSE_ASPECT, availableHeight)
        }
    }
}
