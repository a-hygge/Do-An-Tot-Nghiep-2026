package com.example.vnculturevoicebot.ui.auth

import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.example.vnculturevoicebot.ui.components.AppButton
import com.example.vnculturevoicebot.ui.components.AppIcons
import com.example.vnculturevoicebot.ui.components.AppTextField
import com.example.vnculturevoicebot.ui.components.AuthLayout
import com.example.vnculturevoicebot.ui.components.MascotPose
import com.example.vnculturevoicebot.ui.components.OtpInput
import com.example.vnculturevoicebot.ui.theme.Muted
import com.example.vnculturevoicebot.ui.theme.OnSurface
import com.example.vnculturevoicebot.ui.theme.Primary

@Composable
fun OtpScreen(viewModel: OtpViewModel, onBack: () -> Unit, onDone: () -> Unit) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val resetMode = viewModel.mode == OtpMode.RESET_PASSWORD

    AuthLayout(
        pose = MascotPose.THINK,
        onBack = onBack,
        headerHeight = 170.dp,
    ) {
        Text(
            text = if (resetMode) "Đặt lại mật khẩu" else "Xác nhận email",
            style = MaterialTheme.typography.headlineMedium,
            color = OnSurface,
            textAlign = TextAlign.Center,
            modifier = Modifier.fillMaxWidth(),
        )
        if (state.done) {
            Text(
                text = "Đã đổi mật khẩu. Hãy đăng nhập bằng mật khẩu mới.",
                style = MaterialTheme.typography.bodyMedium,
                color = OnSurface,
                textAlign = TextAlign.Center,
                modifier = Modifier.fillMaxWidth(),
            )
            AppButton("Về màn hình đăng nhập", onClick = onDone)
            return@AuthLayout
        }
        Text(
            text = buildAnnotatedString {
                append("Mình đã gửi mã 6 số tới ")
                withStyle(SpanStyle(fontWeight = FontWeight.Bold, color = OnSurface)) {
                    append(viewModel.email)
                }
                append(". Mã có hiệu lực trong 10 phút.")
            },
            style = MaterialTheme.typography.bodyMedium,
            color = Muted,
            textAlign = TextAlign.Center,
            modifier = Modifier.fillMaxWidth(),
        )
        Spacer(Modifier.height(4.dp))
        OtpInput(
            value = state.code,
            onValueChange = viewModel::onCodeChange,
            enabled = !state.loading,
        )
        if (resetMode) {
            AppTextField(
                value = state.newPassword,
                onValueChange = viewModel::onNewPasswordChange,
                label = "Mật khẩu mới (ít nhất 8 ký tự)",
                leadingIcon = AppIcons.Lock,
                password = true,
                enabled = !state.loading,
                imeAction = ImeAction.Done,
                onDone = viewModel::submit,
            )
        }
        MessageText(error = state.error, notice = state.notice)
        AppButton(
            text = if (resetMode) "Đổi mật khẩu" else "Xác nhận",
            onClick = viewModel::submit,
            loading = state.loading,
        )
        val canResend = !state.loading && state.cooldownSeconds == 0
        TextButton(
            onClick = viewModel::resend,
            enabled = canResend,
            modifier = Modifier.align(Alignment.CenterHorizontally),
        ) {
            Text(
                text = if (state.cooldownSeconds > 0) {
                    "Gửi lại mã sau ${state.cooldownSeconds}s"
                } else {
                    "Gửi lại mã"
                },
                color = if (canResend) Primary else Muted,
                style = MaterialTheme.typography.bodyMedium.copy(fontWeight = FontWeight.SemiBold),
            )
        }
    }
}
