package com.example.vnculturevoicebot.ui.auth

import com.example.vnculturevoicebot.auth.AuthMessages
import com.example.vnculturevoicebot.auth.AuthRepository
import com.example.vnculturevoicebot.auth.Gender
import com.example.vnculturevoicebot.ui.components.BirthYearRange
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

data class CompleteProfileUiState(
    val birthYear: Int,
    val gender: Gender?,
    val loading: Boolean = false,
    val error: String? = null,
)

class CompleteProfileViewModel(
    private val repository: AuthRepository,
    initialBirthYear: Int?,
    initialGender: Gender?,
) : FormViewModel() {
    private val _state = MutableStateFlow(
        CompleteProfileUiState(
            birthYear = initialBirthYear ?: BirthYearRange.defaultYear(BirthYearRange.currentYear()),
            gender = initialGender,
        ),
    )
    val state: StateFlow<CompleteProfileUiState> = _state.asStateFlow()

    override fun setLoading(loading: Boolean) = _state.update { it.copy(loading = loading) }
    override fun setError(message: String?) = _state.update { it.copy(error = message) }

    fun onBirthYearChange(value: Int) = _state.update { it.copy(birthYear = value, error = null) }
    fun onGenderChange(value: Gender?) = _state.update { it.copy(gender = value, error = null) }

    fun submit(onSaved: () -> Unit = {}) {
        val current = _state.value
        if (current.loading) return
        val gender = current.gender ?: return setError(AuthMessages.GENDER_REQUIRED)
        launchAction {
            repository.updateProfile(current.birthYear, gender)
            onSaved()
        }
    }
}
