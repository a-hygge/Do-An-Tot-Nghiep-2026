package com.example.vnculturevoicebot.ui.auth

import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.example.vnculturevoicebot.ui.components.AppButton
import com.example.vnculturevoicebot.ui.components.AppIcons
import com.example.vnculturevoicebot.ui.components.AppTextField
import com.example.vnculturevoicebot.ui.components.AuthLayout
import com.example.vnculturevoicebot.ui.components.MascotPose
import com.example.vnculturevoicebot.ui.theme.Muted
import com.example.vnculturevoicebot.ui.theme.OnSurface

@Composable
fun ForgotScreen(viewModel: ForgotViewModel, onBack: () -> Unit, onReset: (email: String) -> Unit) {
    val state by viewModel.state.collectAsStateWithLifecycle()

    LaunchedEffect(Unit) {
        viewModel.events.collect { event ->
            if (event is ForgotEvent.GoToReset) onReset(event.email)
        }
    }

    AuthLayout(pose = MascotPose.THINK, onBack = onBack) {
        Text(
            text = "Quên mật khẩu",
            style = MaterialTheme.typography.headlineMedium,
            color = OnSurface,
            textAlign = TextAlign.Center,
            modifier = Modifier.fillMaxWidth(),
        )
        Text(
            text = "Nhập email đã đăng ký. Nếu email tồn tại, chúng tôi sẽ gửi mã 6 số để đặt lại mật khẩu.",
            style = MaterialTheme.typography.bodyMedium,
            color = Muted,
            textAlign = TextAlign.Center,
            modifier = Modifier.fillMaxWidth(),
        )
        Spacer(Modifier.height(4.dp))
        AppTextField(
            value = state.email,
            onValueChange = viewModel::onEmailChange,
            label = "Email",
            leadingIcon = AppIcons.Mail,
            keyboardType = KeyboardType.Email,
            enabled = !state.loading,
            imeAction = ImeAction.Done,
            onDone = viewModel::submit,
        )
        MessageText(error = state.error)
        AppButton(
            text = "Gửi mã",
            onClick = viewModel::submit,
            loading = state.loading,
        )
    }
}
