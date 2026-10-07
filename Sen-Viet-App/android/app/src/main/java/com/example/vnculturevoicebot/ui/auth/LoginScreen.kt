package com.example.vnculturevoicebot.ui.auth

import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.example.vnculturevoicebot.R
import com.example.vnculturevoicebot.auth.GoogleSignIn
import com.example.vnculturevoicebot.ui.components.AppButton
import com.example.vnculturevoicebot.ui.components.AppButtonStyle
import com.example.vnculturevoicebot.ui.components.AppIcons
import com.example.vnculturevoicebot.ui.components.AppTextField
import com.example.vnculturevoicebot.ui.components.AuthLayout
import com.example.vnculturevoicebot.ui.components.MascotPose
import com.example.vnculturevoicebot.ui.findActivity
import com.example.vnculturevoicebot.ui.theme.Muted
import com.example.vnculturevoicebot.ui.theme.OnSurface
import com.example.vnculturevoicebot.ui.theme.Outline
import com.example.vnculturevoicebot.ui.theme.Primary

@Composable
fun LoginScreen(
    viewModel: LoginViewModel,
    googleSignIn: GoogleSignIn,
    onRegister: () -> Unit,
    onForgot: () -> Unit,
    onNeedsVerification: (String) -> Unit,
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val activity = LocalContext.current.findActivity()

    LaunchedEffect(Unit) {
        viewModel.events.collect { event ->
            if (event is LoginEvent.NeedsVerification) onNeedsVerification(event.email)
        }
    }

    AuthLayout(pose = MascotPose.GREET) {
        Text(
            text = "Xin chào!",
            style = MaterialTheme.typography.headlineMedium,
            color = OnSurface,
            textAlign = TextAlign.Center,
            modifier = Modifier.fillMaxWidth(),
        )
        Text(
            text = "Đăng nhập để cùng khám phá văn hoá Việt",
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
        )
        AppTextField(
            value = state.password,
            onValueChange = viewModel::onPasswordChange,
            label = "Mật khẩu",
            leadingIcon = AppIcons.Lock,
            password = true,
            enabled = !state.loading,
            imeAction = ImeAction.Done,
            onDone = viewModel::login,
        )
        MessageText(error = state.error)
        AppButton(
            text = "Đăng nhập",
            onClick = viewModel::login,
            style = AppButtonStyle.Primary,
            loading = state.loading,
        )
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(vertical = 4.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            HorizontalDivider(modifier = Modifier.weight(1f), color = Outline)
            Text("hoặc", style = MaterialTheme.typography.bodySmall, color = Muted)
            HorizontalDivider(modifier = Modifier.weight(1f), color = Outline)
        }
        AppButton(
            text = "Tiếp tục với Google",
            onClick = {
                if (activity != null) viewModel.loginWithGoogle { googleSignIn.getIdToken(activity) }
            },
            style = AppButtonStyle.Outline,
            enabled = !state.loading && activity != null,
            leading = {
                Image(
                    painter = painterResource(R.drawable.ic_google),
                    contentDescription = null,
                    modifier = Modifier.size(18.dp),
                )
            },
        )
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.Center,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            TextButton(onClick = onForgot, enabled = !state.loading) {
                Text(
                    text = "Quên mật khẩu?",
                    color = if (!state.loading) Primary else Muted,
                    style = MaterialTheme.typography.bodyMedium.copy(fontWeight = FontWeight.SemiBold),
                )
            }
            Text("·", color = Muted, modifier = Modifier.padding(horizontal = 2.dp))
            TextButton(onClick = onRegister, enabled = !state.loading) {
                Text(
                    text = "Tạo tài khoản",
                    color = if (!state.loading) Primary else Muted,
                    style = MaterialTheme.typography.bodyMedium.copy(fontWeight = FontWeight.SemiBold),
                )
            }
        }
    }
}
