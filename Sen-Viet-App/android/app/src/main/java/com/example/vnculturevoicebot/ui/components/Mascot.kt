package com.example.vnculturevoicebot.ui.components

import androidx.annotation.DrawableRes
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.Surface
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.example.vnculturevoicebot.R
import com.example.vnculturevoicebot.ui.theme.SurfaceTint

/**
 * Các dáng của nhân vật cô hướng dẫn viên văn hoá Việt.
 */
enum class MascotPose(@DrawableRes val res: Int) {
    LISTEN(R.drawable.mascot_listen),
    THINK(R.drawable.mascot_think),
    SPEAK(R.drawable.mascot_speak),
    GREET(R.drawable.mascot_greet),
    HAPPY(R.drawable.mascot_happy),
    SORRY(R.drawable.mascot_sorry),
}

/**
 * Hiển thị toàn thân nhân vật theo dáng [pose].
 */
@Composable
fun MascotImage(
    pose: MascotPose,
    modifier: Modifier = Modifier,
    contentScale: ContentScale = ContentScale.Fit,
    alignment: Alignment = Alignment.Center,
) {
    Image(
        painter = painterResource(pose.res),
        contentDescription = stringResource(R.string.character_name),
        modifier = modifier,
        contentScale = contentScale,
        alignment = alignment,
    )
}

/**
 * Ảnh đại diện tròn gương mặt nhân vật trên nền sen sáng, viền trắng và bóng nhẹ.
 */
@Composable
fun MascotFace(
    size: Dp,
    modifier: Modifier = Modifier,
) {
    Surface(
        modifier = modifier.size(size),
        shape = CircleShape,
        color = SurfaceTint,
        border = BorderStroke(3.dp, Color.White),
        shadowElevation = 4.dp,
    ) {
        Image(
            painter = painterResource(R.drawable.mascot_face),
            contentDescription = stringResource(R.string.character_name),
            contentScale = ContentScale.Crop,
            modifier = Modifier
                .fillMaxSize()
                .clip(CircleShape),
        )
    }
}
