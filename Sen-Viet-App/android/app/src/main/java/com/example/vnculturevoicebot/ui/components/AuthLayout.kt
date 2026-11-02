package com.example.vnculturevoicebot.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Icon
import androidx.compose.material3.Surface
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.example.vnculturevoicebot.ui.theme.Background
import com.example.vnculturevoicebot.ui.theme.OnSurface
import com.example.vnculturevoicebot.ui.theme.Surface as SurfaceColor
import com.example.vnculturevoicebot.ui.theme.SurfaceTint
import kotlin.math.max

/**
 * Bố cục chung cho các màn đăng nhập/đăng ký/OTP: nhân vật trên nền sen sáng
 * và tấm biểu mẫu trắng bo tròn chồng lên bên dưới, cuộn được khi mở bàn phím.
 */
@Composable
fun AuthLayout(
    pose: MascotPose,
    onBack: (() -> Unit)? = null,
    headerHeight: Dp = 220.dp,
    content: @Composable ColumnScope.() -> Unit,
) {
    val overlap = 24.dp
    Box(
        modifier = Modifier
            .fillMaxSize()
            .background(Background),
    ) {
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .height(headerHeight)
                .drawBehind {
                    drawRect(
                        brush = Brush.radialGradient(
                            colors = listOf(SurfaceTint, Background),
                            center = Offset(size.width / 2f, size.height),
                            radius = max(size.width, size.height) * 0.85f,
                        ),
                    )
                }
                .clipToBounds(),
        ) {
            MascotImage(
                pose = pose,
                contentScale = ContentScale.FillWidth,
                alignment = Alignment.TopCenter,
                modifier = Modifier
                    .fillMaxWidth(0.62f)
                    .align(Alignment.TopCenter)
                    .statusBarsPadding()
                    .padding(top = 8.dp),
            )
            if (onBack != null) {
                GlassSurface(
                    modifier = Modifier
                        .align(Alignment.TopStart)
                        .statusBarsPadding()
                        .padding(start = 16.dp, top = 12.dp)
                        .size(40.dp)
                        .clip(CircleShape)
                        .clickable(onClick = onBack),
                    shape = CircleShape,
                ) {
                    Icon(
                        imageVector = AppIcons.ChevronLeft,
                        contentDescription = "Quay lại",
                        tint = OnSurface,
                        modifier = Modifier.size(20.dp),
                    )
                }
            }
        }

        Surface(
            modifier = Modifier
                .fillMaxSize()
                .padding(top = (headerHeight - overlap).coerceAtLeast(0.dp)),
            shape = RoundedCornerShape(topStart = 26.dp, topEnd = 26.dp),
            color = SurfaceColor,
            shadowElevation = 2.dp,
        ) {
            Column(
                modifier = Modifier
                    .fillMaxSize()
                    .imePadding()
                    .navigationBarsPadding()
                    .verticalScroll(rememberScrollState())
                    .padding(horizontal = 22.dp, vertical = 22.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp),
                content = content,
            )
        }
    }
}
