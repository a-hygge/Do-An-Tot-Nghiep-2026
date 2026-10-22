package com.example.vnculturevoicebot.ui.auth

import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.example.vnculturevoicebot.ui.components.AppButton
import com.example.vnculturevoicebot.ui.components.AuthLayout
import com.example.vnculturevoicebot.ui.components.BirthYearWheel
import com.example.vnculturevoicebot.ui.components.GenderSelector
import com.example.vnculturevoicebot.ui.components.MascotPose
import com.example.vnculturevoicebot.ui.theme.Muted
import com.example.vnculturevoicebot.ui.theme.OnSurface

/** Màn hình bắt buộc một lần sau đăng nhập cho tài khoản chưa có năm sinh/giới tính. */
@Composable
fun CompleteProfileScreen(viewModel: CompleteProfileViewModel) {
    val state by viewModel.state.collectAsStateWithLifecycle()

    AuthLayout(pose = MascotPose.GREET, onBack = null) {
        Text(
            text = "Làm quen nhé",
            style = MaterialTheme.typography.headlineMedium,
            color = OnSurface,
            textAlign = TextAlign.Center,
            modifier = Modifier.fillMaxWidth(),
        )
        Text(
            text = "Cho Sen Việt biết năm sinh và giới tính để xưng hô cho đúng. Bạn có thể sửa lại trong mục Tài khoản.",
            style = MaterialTheme.typography.bodyMedium,
            color = Muted,
            textAlign = TextAlign.Center,
            modifier = Modifier.fillMaxWidth(),
        )
        Spacer(Modifier.height(4.dp))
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
            text = "Giới tính",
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
            text = "Tiếp tục",
            onClick = { viewModel.submit() },
            loading = state.loading,
        )
    }
}
