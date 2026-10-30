package com.example.vnculturevoicebot.ui.components

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.example.vnculturevoicebot.ui.theme.Danger
import com.example.vnculturevoicebot.ui.theme.Muted
import com.example.vnculturevoicebot.ui.theme.OnSurface
import com.example.vnculturevoicebot.ui.theme.Outline
import com.example.vnculturevoicebot.ui.theme.PrimaryStrong
import com.example.vnculturevoicebot.ui.theme.Surface

enum class AppButtonStyle {
    Primary,
    Outline,
    Danger,
}

/**
 * Nút bấm thống nhất theo chủ đề sáng (chính, viền hoặc cảnh báo), có trạng thái tải.
 */
@Composable
fun AppButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    style: AppButtonStyle = AppButtonStyle.Primary,
    loading: Boolean = false,
    enabled: Boolean = true,
    leading: (@Composable () -> Unit)? = null,
) {
    val containerColor = when (style) {
        AppButtonStyle.Primary -> PrimaryStrong
        AppButtonStyle.Outline -> Surface
        AppButtonStyle.Danger -> Surface
    }
    val contentColor = when (style) {
        AppButtonStyle.Primary -> Color.White
        AppButtonStyle.Outline -> OnSurface
        AppButtonStyle.Danger -> Danger
    }
    val border = when (style) {
        AppButtonStyle.Primary -> null
        AppButtonStyle.Outline -> BorderStroke(1.5.dp, Outline)
        AppButtonStyle.Danger -> BorderStroke(1.5.dp, Danger.copy(alpha = 0.4f))
    }
    val elevation = when (style) {
        AppButtonStyle.Primary -> ButtonDefaults.buttonElevation(
            defaultElevation = 3.dp,
            pressedElevation = 1.dp,
            disabledElevation = 0.dp,
        )
        AppButtonStyle.Outline, AppButtonStyle.Danger -> ButtonDefaults.buttonElevation(
            defaultElevation = 0.dp,
            pressedElevation = 0.dp,
            disabledElevation = 0.dp,
        )
    }

    Button(
        onClick = onClick,
        enabled = enabled && !loading,
        modifier = modifier
            .fillMaxWidth()
            .height(50.dp),
        shape = RoundedCornerShape(25.dp),
        colors = ButtonDefaults.buttonColors(
            containerColor = containerColor,
            contentColor = contentColor,
            disabledContainerColor = if (style == AppButtonStyle.Primary) {
                PrimaryStrong.copy(alpha = 0.45f)
            } else {
                Surface.copy(alpha = 0.7f)
            },
            disabledContentColor = if (style == AppButtonStyle.Primary) {
                Color.White.copy(alpha = 0.85f)
            } else {
                Muted
            },
        ),
        border = border,
        elevation = elevation,
        contentPadding = PaddingValues(horizontal = 20.dp),
    ) {
        if (loading) {
            CircularProgressIndicator(
                modifier = Modifier.size(20.dp),
                strokeWidth = 2.dp,
                color = contentColor,
            )
        } else {
            if (leading != null) {
                leading()
                Spacer(Modifier.width(10.dp))
            }
            Text(
                text = text,
                style = MaterialTheme.typography.labelLarge.copy(fontWeight = FontWeight.SemiBold),
            )
        }
    }
}
