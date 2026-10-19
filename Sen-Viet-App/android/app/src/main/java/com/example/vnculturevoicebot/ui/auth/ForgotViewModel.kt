package com.example.vnculturevoicebot.ui.auth

import com.example.vnculturevoicebot.auth.AuthMessages
import com.example.vnculturevoicebot.auth.AuthRepository
import com.example.vnculturevoicebot.auth.Validation
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.receiveAsFlow
import kotlinx.coroutines.flow.update

data class ForgotUiState(
    val email: String = "",
    val loading: Boolean = false,
    val error: String? = null,
)

sealed interface ForgotEvent {
    data class GoToReset(val email: String) : ForgotEvent
}

class ForgotViewModel(private val repository: AuthRepository) : FormViewModel() {
    private val _state = MutableStateFlow(ForgotUiState())
    val state: StateFlow<ForgotUiState> = _state.asStateFlow()

    private val _events = Channel<ForgotEvent>(Channel.BUFFERED)
    val events = _events.receiveAsFlow()

    override fun setLoading(loading: Boolean) = _state.update { it.copy(loading = loading) }
    override fun setError(message: String?) = _state.update { it.copy(error = message) }

    fun onEmailChange(value: String) = _state.update { it.copy(email = value, error = null) }

    fun submit() {
        val current = _state.value
        if (current.loading) return
        val email = current.email.trim()
        if (!Validation.isValidEmail(email)) return setError(AuthMessages.EMAIL_INVALID)
        launchAction {
            repository.forgotPassword(email)
            _events.send(ForgotEvent.GoToReset(email))
        }
    }
}
