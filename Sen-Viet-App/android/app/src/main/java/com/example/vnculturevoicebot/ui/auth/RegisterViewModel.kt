package com.example.vnculturevoicebot.ui.auth

import com.example.vnculturevoicebot.auth.ApiException
import com.example.vnculturevoicebot.auth.AuthMessages
import com.example.vnculturevoicebot.auth.AuthRepository
import com.example.vnculturevoicebot.auth.CODE_MAIL_SEND_FAILED
import com.example.vnculturevoicebot.auth.Gender
import com.example.vnculturevoicebot.auth.Validation
import com.example.vnculturevoicebot.ui.components.BirthYearRange
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.receiveAsFlow
import kotlinx.coroutines.flow.update

data class RegisterUiState(
    val displayName: String = "",
    val email: String = "",
    val password: String = "",
    val birthYear: Int = BirthYearRange.defaultYear(BirthYearRange.currentYear()),
    val gender: Gender? = null,
    val loading: Boolean = false,
    val error: String? = null,
)

sealed interface RegisterEvent {
    data class GoToOtp(val email: String, val notice: String? = null) : RegisterEvent
}

class RegisterViewModel(private val repository: AuthRepository) : FormViewModel() {
    private val _state = MutableStateFlow(RegisterUiState())
    val state: StateFlow<RegisterUiState> = _state.asStateFlow()

    private val _events = Channel<RegisterEvent>(Channel.BUFFERED)
    val events = _events.receiveAsFlow()

    override fun setLoading(loading: Boolean) = _state.update { it.copy(loading = loading) }
    override fun setError(message: String?) = _state.update { it.copy(error = message) }

    fun onDisplayNameChange(value: String) = _state.update { it.copy(displayName = value, error = null) }
    fun onEmailChange(value: String) = _state.update { it.copy(email = value, error = null) }
    fun onPasswordChange(value: String) = _state.update { it.copy(password = value, error = null) }
    fun onBirthYearChange(value: Int) = _state.update { it.copy(birthYear = value, error = null) }
    fun onGenderChange(value: Gender?) = _state.update { it.copy(gender = value, error = null) }

    fun register() {
        val current = _state.value
        if (current.loading) return
        val name = current.displayName.trim()
        val email = current.email.trim()
        if (!Validation.isValidName(name)) return setError(AuthMessages.NAME_INVALID)
        if (!Validation.isValidEmail(email)) return setError(AuthMessages.EMAIL_INVALID)
        if (!Validation.isValidPassword(current.password)) return setError(AuthMessages.PASSWORD_SHORT)
        val gender = current.gender ?: return setError(AuthMessages.GENDER_REQUIRED)
        launchAction {
            try {
                repository.register(email, current.password, name, current.birthYear, gender)
                _events.send(RegisterEvent.GoToOtp(email))
            } catch (e: ApiException) {
                // Tài khoản và mã OTP đã được lưu; người dùng bấm "Gửi lại" ở màn hình OTP.
                if (e.code == CODE_MAIL_SEND_FAILED) _events.send(RegisterEvent.GoToOtp(email, e.message)) else throw e
            }
        }
    }
}
