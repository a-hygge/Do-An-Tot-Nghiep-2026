package com.example.vnculturevoicebot.ui.auth

import androidx.lifecycle.viewModelScope
import com.example.vnculturevoicebot.auth.ApiException
import com.example.vnculturevoicebot.auth.AuthMessages
import com.example.vnculturevoicebot.auth.AuthRepository
import com.example.vnculturevoicebot.auth.CODE_RATE_LIMITED
import com.example.vnculturevoicebot.auth.OtpPurpose
import com.example.vnculturevoicebot.auth.Validation
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

enum class OtpMode { VERIFY_EMAIL, RESET_PASSWORD }

data class OtpUiState(
    val code: String = "",
    val newPassword: String = "",
    val loading: Boolean = false,
    val error: String? = null,
    val notice: String? = null,
    val cooldownSeconds: Int = 0,
    /** Chỉ dùng ở chế độ đặt lại mật khẩu: đã đổi mật khẩu xong. */
    val done: Boolean = false,
)

class OtpViewModel(
    val email: String,
    val mode: OtpMode,
    private val repository: AuthRepository,
    initialNotice: String? = null,
) : FormViewModel() {

    private val _state = MutableStateFlow(OtpUiState(notice = initialNotice))
    val state: StateFlow<OtpUiState> = _state.asStateFlow()

    private var cooldownJob: Job? = null

    init {
        // Mã vừa được gửi ngay trước khi tới màn hình này.
        startCooldown(DEFAULT_COOLDOWN_S)
    }

    override fun setLoading(loading: Boolean) = _state.update { it.copy(loading = loading) }
    override fun setError(message: String?) = _state.update { it.copy(error = message) }

    fun onCodeChange(raw: String) {
        val digits = raw.filter(Char::isDigit).take(Validation.OTP_LENGTH)
        _state.update { it.copy(code = digits, error = null) }
        if (mode == OtpMode.VERIFY_EMAIL && digits.length == Validation.OTP_LENGTH) submit()
    }

    fun onNewPasswordChange(value: String) = _state.update { it.copy(newPassword = value, error = null) }

    fun submit() {
        val current = _state.value
        if (current.loading) return
        if (current.code.length != Validation.OTP_LENGTH) return setError(AuthMessages.CODE_INCOMPLETE)
        when (mode) {
            OtpMode.VERIFY_EMAIL -> launchAction { repository.verifyEmail(email, current.code) }
            OtpMode.RESET_PASSWORD -> {
                if (!Validation.isValidPassword(current.newPassword)) return setError(AuthMessages.PASSWORD_SHORT)
                launchAction {
                    repository.resetPassword(email, current.code, current.newPassword)
                    _state.update { it.copy(done = true) }
                }
            }
        }
    }

    fun resend() {
        val current = _state.value
        if (current.loading || current.cooldownSeconds > 0) return
        val purpose = if (mode == OtpMode.VERIFY_EMAIL) OtpPurpose.VERIFY_EMAIL else OtpPurpose.RESET_PASSWORD
        launchAction {
            try {
                repository.resendOtp(email, purpose)
                _state.update { it.copy(notice = AuthMessages.RESENT) }
                startCooldown(DEFAULT_COOLDOWN_S)
            } catch (e: ApiException) {
                if (e.code == CODE_RATE_LIMITED) startCooldown(e.retryAfter ?: DEFAULT_COOLDOWN_S)
                throw e
            }
        }
    }

    private fun startCooldown(seconds: Int) {
        cooldownJob?.cancel()
        _state.update { it.copy(cooldownSeconds = seconds) }
        cooldownJob = viewModelScope.launch {
            var left = seconds
            while (left > 0) {
                delay(1_000)
                left--
                _state.update { it.copy(cooldownSeconds = left) }
            }
        }
    }

    private companion object {
        const val DEFAULT_COOLDOWN_S = 60
    }
}
