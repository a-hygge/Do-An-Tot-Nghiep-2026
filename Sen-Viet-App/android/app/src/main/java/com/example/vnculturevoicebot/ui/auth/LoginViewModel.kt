package com.example.vnculturevoicebot.ui.auth

import com.example.vnculturevoicebot.auth.ApiException
import com.example.vnculturevoicebot.auth.AuthMessages
import com.example.vnculturevoicebot.auth.AuthRepository
import com.example.vnculturevoicebot.auth.CODE_EMAIL_NOT_VERIFIED
import com.example.vnculturevoicebot.auth.GoogleResult
import com.example.vnculturevoicebot.auth.Validation
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.receiveAsFlow
import kotlinx.coroutines.flow.update

data class LoginUiState(
    val email: String = "",
    val password: String = "",
    val loading: Boolean = false,
    val error: String? = null,
)

sealed interface LoginEvent {
    data class NeedsVerification(val email: String) : LoginEvent
}

class LoginViewModel(private val repository: AuthRepository) : FormViewModel() {
    private val _state = MutableStateFlow(LoginUiState())
    val state: StateFlow<LoginUiState> = _state.asStateFlow()

    private val _events = Channel<LoginEvent>(Channel.BUFFERED)
    val events = _events.receiveAsFlow()

    override fun setLoading(loading: Boolean) = _state.update { it.copy(loading = loading) }
    override fun setError(message: String?) = _state.update { it.copy(error = message) }

    fun onEmailChange(value: String) = _state.update { it.copy(email = value, error = null) }
    fun onPasswordChange(value: String) = _state.update { it.copy(password = value, error = null) }

    fun login() {
        val current = _state.value
        if (current.loading) return
        val email = current.email.trim()
        if (!Validation.isValidEmail(email)) return setError(AuthMessages.EMAIL_INVALID)
        if (current.password.isEmpty()) return setError(AuthMessages.PASSWORD_REQUIRED)
        launchAction {
            try {
                repository.login(email, current.password)
            } catch (e: ApiException) {
                if (e.code == CODE_EMAIL_NOT_VERIFIED) _events.send(LoginEvent.NeedsVerification(email)) else throw e
            }
        }
    }

    /** `fetchIdToken` hiện hộp thoại Google (cần Activity) nên do màn hình truyền vào. */
    fun loginWithGoogle(fetchIdToken: suspend () -> GoogleResult) {
        if (_state.value.loading) return
        launchAction {
            when (val result = fetchIdToken()) {
                is GoogleResult.Token -> repository.googleLogin(result.idToken)
                GoogleResult.Cancelled -> Unit
                is GoogleResult.Failure -> throw ApiException("google_failed", result.message)
            }
        }
    }
}
