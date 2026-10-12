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
import com.example.vnculturevoicebot.ui.components.BirthYearWheel
import com.example.vnculturevoicebot.ui.components.GenderSelector
import com.example.vnculturevoicebot.ui.components.MascotPose
import com.example.vnculturevoicebot.ui.theme.Muted
import com.example.vnculturevoicebot.ui.theme.OnSurface

@Composable
fun RegisterScreen(
    viewModel: RegisterViewModel,
    onBack: () -> Unit,
    onOtp: (email: String, notice: String?) -> Unit,
) {
    val state by viewModel.state.collectAsStateWithLifecycle()

    LaunchedEffect(Unit) {
        viewModel.events.collect { event ->
            if (event is RegisterEvent.GoToOtp) onOtp(event.email, event.notice)
        }
    }

    AuthLayout(pose = MascotPose.GREET, onBack = onBack) {
        Text(
            text = "Tạo tài khoản",
            style = MaterialTheme.typography.headlineMedium,
            color = OnSurface,
            textAlign = TextAlign.Center,
            modifier = Modifier.fillMaxWidth(),
        )
        Spacer(Modifier.height(4.dp))
        AppTextField(
            value = state.displayName,
            onValueChange = viewModel::onDisplayNameChange,
            label = "Tên hiển thị",
            leadingIcon = AppIcons.User,
            enabled = !state.loading,
        )
        AppTextField(
            value = state.email,
            onValueChange = viewModel::onEmailChange,
            label = "Email",
            leadingIcon = AppIcons.Mail,
            keyboardType = KeyboardType.Email,
            enabled = !state.loading,
        )
        AppTextField(
            value = state.password,
            onValueChange = viewModel::onPasswordChange,
            label = "Mật khẩu (ít nhất 8 ký tự)",
            leadingIcon = AppIcons.Lock,
            password = true,
            enabled = !state.loading,
            imeAction = ImeAction.Done,
            onDone = viewModel::register,
        )
        Text(
            text = "Năm sinh",
            style = MaterialTheme.typography.labelLarge,
            color = Muted,
        )
        BirthYearWheel(
            year = state.birthYear,
            onYearChange = viewModel::onBirthYearChange,
        )
        Text(
            text = "Giới tính (để Sen Việt xưng hô cho đúng)",
            style = MaterialTheme.typography.labelLarge,
            color = Muted,
        )
        GenderSelector(
            selected = state.gender,
            onSelect = viewModel::onGenderChange,
            enabled = !state.loading,
        )
        MessageText(error = state.error)
        AppButton(
            text = "Tạo tài khoản",
            onClick = viewModel::register,
            loading = state.loading,
        )
    }
}
