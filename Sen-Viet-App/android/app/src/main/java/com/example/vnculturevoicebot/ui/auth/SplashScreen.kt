package com.example.vnculturevoicebot.ui.auth

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.example.vnculturevoicebot.R
import com.example.vnculturevoicebot.ui.components.AppButton
import com.example.vnculturevoicebot.ui.components.AppIcons
import com.example.vnculturevoicebot.ui.components.MascotFace
import com.example.vnculturevoicebot.ui.theme.Background
import com.example.vnculturevoicebot.ui.theme.Danger
import com.example.vnculturevoicebot.ui.theme.Muted
import com.example.vnculturevoicebot.ui.theme.OnSurface
import com.example.vnculturevoicebot.ui.theme.Primary

/** Màn hình chờ khi khôi phục phiên; có nút "Thử lại" khi lỗi mạng. */
@Composable
fun SplashScreen(message: String, onRetry: (() -> Unit)?) {
    Surface(
        modifier = Modifier.fillMaxSize(),
        color = Background,
    ) {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(24.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp, Alignment.CenterVertically),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            MascotFace(size = 112.dp)
            Spacer(Modifier.height(4.dp))
            Text(
                text = stringResource(R.string.app_name),
                style = MaterialTheme.typography.headlineMedium,
                color = OnSurface,
                textAlign = TextAlign.Center,
            )
            Text(
                text = "Hướng dẫn viên văn hoá Việt",
                style = MaterialTheme.typography.bodyMedium,
                color = Muted,
                textAlign = TextAlign.Center,
            )
            Spacer(Modifier.height(12.dp))
            if (onRetry == null) {
                CircularProgressIndicator(
                    modifier = Modifier.size(28.dp),
                    strokeWidth = 2.5.dp,
                    color = Primary,
                )
                Text(
                    text = message,
                    style = MaterialTheme.typography.bodyMedium,
                    color = Muted,
                    textAlign = TextAlign.Center,
                )
            } else {
                Text(
                    text = message,
                    style = MaterialTheme.typography.bodyMedium,
                    color = Danger,
                    textAlign = TextAlign.Center,
                )
                AppButton(
                    text = "Thử lại",
                    onClick = onRetry,
                    modifier = Modifier.widthIn(max = 220.dp),
                    leading = {
                        Icon(
                            imageVector = AppIcons.RefreshCw,
                            contentDescription = null,
                            modifier = Modifier.size(18.dp),
                        )
                    },
                )
            }
        }
    }
}
