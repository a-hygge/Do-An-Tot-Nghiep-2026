package com.example.vnculturevoicebot.ui.components

import androidx.annotation.DrawableRes
import androidx.compose.animation.Crossfade
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.graphics.TransformOrigin
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.example.vnculturevoicebot.R
import kotlin.random.Random
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.flow.emptyFlow

/**
 * Sân khấu: nền ao sen phủ kín, Sen Việt đứng giữa, neo phía dưới.
 *
 * @param topInset khoảng chừa phía trên (dưới thanh trạng thái) cho pill trạng thái.
 * @param bottomInset khoảng từ đáy sân khấu tới chân nhân vật; phần thân dưới có thể nằm sau các điều khiển kính mờ.
 * @param mouthLevel độ lớn giọng bot, dùng để nhép miệng khi dáng Đang nói.
 */
@Composable
fun AvatarStage(
    pose: MascotPose,
    modifier: Modifier = Modifier,
    topInset: Dp = 0.dp,
    bottomInset: Dp = 0.dp,
    mouthLevel: Flow<Float> = emptyFlow(),
) {
    Box(modifier = modifier.fillMaxSize()) {
        Image(
            painter = painterResource(R.drawable.pond_background),
            contentDescription = null,
            modifier = Modifier.fillMaxSize(),
            contentScale = ContentScale.Crop,
        )
        BoxWithConstraints(
            modifier = Modifier
                .fillMaxSize()
                .statusBarsPadding()
                .padding(top = topInset, bottom = bottomInset),
        ) {
            val density = LocalDensity.current
            val avatar = AvatarLayout.size(
                availableWidth = with(density) { maxWidth.toPx() },
                availableHeight = with(density) { maxHeight.toPx() },
            )
            MascotMotion(
                pose = pose,
                mouthLevel = mouthLevel,
                modifier = Modifier
                    .align(Alignment.BottomCenter)
                    .size(
                        width = with(density) { avatar.width.toDp() },
                        height = with(density) { avatar.height.toDp() },
                    ),
            )
        }
    }
}

/**
 * Chuyển động mức A: thở nhẹ, đung đưa rất nhỏ, nhún khi đổi dáng, mờ chéo giữa các dáng.
 * Mọi biến đổi lấy gốc ở chân nhân vật để người không bị trượt khỏi mặt nước.
 */
@Composable
private fun MascotMotion(pose: MascotPose, mouthLevel: Flow<Float>, modifier: Modifier = Modifier) {
    val idle = rememberInfiniteTransition(label = "mascot-idle")
    val breath by idle.animateFloat(
        initialValue = 0f,
        targetValue = 1f,
        animationSpec = infiniteRepeatable(tween(3_200, easing = FastOutSlowInEasing), RepeatMode.Reverse),
        label = "breath",
    )
    val sway by idle.animateFloat(
        initialValue = -1f,
        targetValue = 1f,
        animationSpec = infiniteRepeatable(tween(4_600, easing = FastOutSlowInEasing), RepeatMode.Reverse),
        label = "sway",
    )
    val bounce = remember { Animatable(0f) }
    LaunchedEffect(pose) {
        bounce.snapTo(1f)
        bounce.animateTo(0f, spring(dampingRatio = 0.45f, stiffness = Spring.StiffnessLow))
    }

    Box(
        modifier = modifier.graphicsLayer {
            transformOrigin = TransformOrigin(0.5f, 1f)
            scaleY = 1f + 0.012f * breath - 0.03f * bounce.value
            scaleX = 1f - 0.004f * breath + 0.015f * bounce.value
            rotationZ = 0.9f * sway
        },
    ) {
        Crossfade(targetState = pose, animationSpec = tween(220), label = "mascot-pose") { current ->
            Image(
                painter = painterResource(current.res),
                contentDescription = stringResource(R.string.character_name),
                modifier = Modifier.fillMaxSize(),
                contentScale = ContentScale.Fit,
                alignment = Alignment.BottomCenter,
            )
        }
        FaceOverlays(pose = pose, mouthLevel = mouthLevel, modifier = Modifier.fillMaxSize())
    }
}

/**
 * Mảnh ghép chớp mắt và miệng nhép, nằm trong cùng lớp chuyển động với ảnh dáng nên đung đưa theo cô.
 * Toạ độ mảnh lấy từ [FaceMap]; hộp chứa có đúng tỉ lệ ảnh dáng nên toạ độ theo phần trăm luôn khớp.
 */
@Composable
private fun FaceOverlays(pose: MascotPose, mouthLevel: Flow<Float>, modifier: Modifier = Modifier) {
    var blinking by remember { mutableStateOf(false) }
    var mouth by remember { mutableStateOf(MouthShape.CLOSED) }

    LaunchedEffect(pose) {
        blinking = false
        if (!pose.canBlink()) return@LaunchedEffect
        while (true) {
            delay(blinkDelayMs(Random.nextFloat()))
            blinking = true
            delay(BLINK_DURATION_MS)
            blinking = false
        }
    }

    LaunchedEffect(mouthLevel) {
        val smoother = MouthSmoother()
        mouthLevel.collectLatest { level ->
            mouth = mouthShapeFor(smoother.next(level))
            delay(LEVEL_SILENCE_MS)
            smoother.reset()
            mouth = MouthShape.CLOSED
        }
    }

    val mouthAlpha by animateFloatAsState(
        targetValue = if (pose == MascotPose.SPEAK) 1f else 0f,
        animationSpec = tween(220),
        label = "mouth-alpha",
    )

    BoxWithConstraints(modifier = modifier) {
        if (blinking && pose.canBlink()) {
            FacePatch(R.drawable.mascot_blink_left, FaceMap.EYE_LEFT, maxWidth, maxHeight)
            FacePatch(R.drawable.mascot_blink_right, FaceMap.EYE_RIGHT, maxWidth, maxHeight)
        }
        if (mouthAlpha > 0f) {
            FacePatch(mouth.drawable(), FaceMap.MOUTH, maxWidth, maxHeight, Modifier.alpha(mouthAlpha))
        }
    }
}

@Composable
private fun FacePatch(
    @DrawableRes res: Int,
    rect: FaceRect,
    width: Dp,
    height: Dp,
    modifier: Modifier = Modifier,
) {
    Image(
        painter = painterResource(res),
        contentDescription = null,
        modifier = modifier
            .offset(x = width * rect.leftFraction, y = height * rect.topFraction)
            .size(width = width * rect.widthFraction, height = height * rect.heightFraction),
        contentScale = ContentScale.FillBounds,
    )
}

@DrawableRes
private fun MouthShape.drawable(): Int = when (this) {
    MouthShape.CLOSED -> R.drawable.mascot_mouth_closed
    MouthShape.SMALL -> R.drawable.mascot_mouth_small
    MouthShape.OPEN -> R.drawable.mascot_mouth_open
    MouthShape.WIDE -> R.drawable.mascot_mouth_wide
}
