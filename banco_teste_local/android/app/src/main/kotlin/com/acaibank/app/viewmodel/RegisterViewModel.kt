package com.acaibank.app.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.acaibank.app.data.BankRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class RegisterUiState(
    val name: String = "",
    val email: String = "",
    val password: String = "",
    val referralCode: String = "",
    val isLoading: Boolean = false,
    val error: String? = null,
    val registered: Boolean = false,
)

class RegisterViewModel(private val repository: BankRepository) : ViewModel() {

    private val _uiState = MutableStateFlow(RegisterUiState())
    val uiState: StateFlow<RegisterUiState> = _uiState.asStateFlow()

    fun onNameChange(value: String) {
        _uiState.update { it.copy(name = value, error = null) }
    }

    fun onEmailChange(value: String) {
        _uiState.update { it.copy(email = value, error = null) }
    }

    fun onPasswordChange(value: String) {
        _uiState.update { it.copy(password = value, error = null) }
    }

    fun onReferralCodeChange(value: String) {
        _uiState.update { it.copy(referralCode = value, error = null) }
    }

    fun register() {
        val state = _uiState.value
        if (state.name.isBlank() || state.email.isBlank() || state.password.length < 6) {
            _uiState.update { it.copy(error = "Preencha nome, email e uma senha com 6+ caracteres") }
            return
        }

        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, error = null) }
            val registerResult = repository.register(
                state.name.trim(),
                state.email.trim(),
                state.password,
                state.referralCode.trim().ifBlank { null },
            )
            registerResult.fold(
                onSuccess = {
                    val loginResult = repository.login(state.email.trim(), state.password)
                    loginResult.fold(
                        onSuccess = { _uiState.update { it.copy(isLoading = false, registered = true) } },
                        onFailure = { error ->
                            _uiState.update { it.copy(isLoading = false, error = error.message) }
                        },
                    )
                },
                onFailure = { error ->
                    _uiState.update { it.copy(isLoading = false, error = error.message ?: "Não foi possível criar a conta") }
                },
            )
        }
    }
}
