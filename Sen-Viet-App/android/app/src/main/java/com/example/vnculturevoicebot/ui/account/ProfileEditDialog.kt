package com.example.vnculturevoicebot.ui.account

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.example.vnculturevoicebot.auth.ApiException
import com.example.vnculturevoicebot.auth.AuthMessages
import com.example.vnculturevoicebot.auth.Gender
import com.example.vnculturevoicebot.auth.UserDto
import com.example.vnculturevoicebot.ui.auth.MessageText
import com.example.vnculturevoicebot.ui.components.BirthYearRange
import com.example.vnculturevoicebot.ui.components.BirthYearWheel
import com.example.vnculturevoicebot.ui.components.GenderSelector
import com.example.vnculturevoicebot.ui.theme.Muted
import com.example.vnculturevoicebot.ui.theme.OnSurface
import com.example.vnculturevoicebot.ui.theme.Primary
import com.example.vnculturevoicebot.ui.theme.Surface
import kotlinx.coroutines.launch

/** Hộp thoại chỉnh sửa năm sinh và giới tính trong màn Tài khoản. */
@Composable
fun ProfileEditDialog(
    user: UserDto,
    onSave: suspend (birthYear: Int, gender: Gender) -> Unit,
    onDismiss: () -> Unit,
) {
    val scope = rememberCoroutineScope()
    var birthYear by remember {
        mutableIntStateOf(user.birthYear ?: BirthYearRange.defaultYear(BirthYearRange.currentYear()))
    }
    var gender by remember { mutableStateOf(Gender.fromWire(user.gender)) }
    var saving by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }

    val canSave = gender != null && !saving

    AlertDialog(
        onDismissRequest = { if (!saving) onDismiss() },
        containerColor = Surface,
        title = {
            Text(
                text = "Cách xưng hô",
                style = MaterialTheme.typography.titleLarge,
                color = OnSurface,
            )
        },
        text = {
            Column(
                modifier = Modifier.verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                Text(
                    text = "Năm sinh",
                    style = MaterialTheme.typography.labelLarge,
                    color = Muted,
                )
                BirthYearWheel(
                    year = birthYear,
                    onYearChange = {
                        birthYear = it
                        error = null
                    },
                    fadeColor = Surface,
                )
                Text(
                    text = "Giới tính",
                    style = MaterialTheme.typography.labelLarge,
                    color = Muted,
                )
                GenderSelector(
                    selected = gender,
                    onSelect = {
                        gender = it
                        error = null
                    },
                    enabled = !saving,
                )
                MessageText(error = error)
            }
        },
        dismissButton = {
            TextButton(
                onClick = onDismiss,
                enabled = !saving,
            ) {
                Text(
                    text = "Huỷ",
                    color = if (saving) Muted else Primary,
                    style = MaterialTheme.typography.labelLarge,
                )
            }
        },
        confirmButton = {
            TextButton(
                enabled = canSave,
                onClick = {
                    val selectedGender = gender ?: return@TextButton
                    saving = true
                    error = null
                    scope.launch {
                        try {
                            onSave(birthYear, selectedGender)
                            onDismiss()
                        } catch (e: ApiException) {
                            error = e.message ?: AuthMessages.GENERIC
                            saving = false
                        }
                    }
                },
            ) {
                Text(
                    text = if (saving) "Đang lưu…" else "Lưu",
                    color = if (canSave) Primary else Muted,
                    style = MaterialTheme.typography.labelLarge.copy(fontWeight = FontWeight.SemiBold),
                )
            }
        },
    )
}
