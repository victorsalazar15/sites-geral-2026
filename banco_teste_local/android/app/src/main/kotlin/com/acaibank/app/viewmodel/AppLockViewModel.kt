package com.acaibank.app.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.acaibank.app.data.BankRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

private const val PIN_LENGTH = 4

data class AppLockUiState(
    val pin: String = "",
    val error: String? = null,
    val unlocked: Boolean = false,
    val biometricEnabled: Boolean = false,
    val loggedOut: Boolean = false,
)

class AppLockViewModel(private val repository: BankRepository) : ViewModel() {

    private val _uiState = MutableStateFlow(AppLockUiState())
    val uiState: StateFlow<AppLockUiState> = _uiState.asStateFlow()

    init {
        viewModelScope.launch {
            _uiState.update { it.copy(biometricEnabled = repository.isBiometricEnabled()) }
        }
    }

    fun onDigit(digit: Char) {
        val newPin = (_uiState.value.pin + digit).take(PIN_LENGTH)
        _uiState.update { it.copy(pin = newPin, error = null) }
        if (newPin.length == PIN_LENGTH) {
            verifyPin(newPin)
        }
    }

    fun onBackspace() {
        _uiState.update { it.copy(pin = it.pin.dropLast(1), error = null) }
    }

    private fun verifyPin(pin: String) {
        viewModelScope.launch {
            if (repository.verifyPin(pin)) {
                _uiState.update { it.copy(unlocked = true) }
            } else {
                _uiState.update { it.copy(pin = "", error = "PIN incorreto") }
            }
        }
    }

    fun onBiometricSuccess() {
        _uiState.update { it.copy(unlocked = true) }
    }

    fun logout() {
        viewModelScope.launch {
            repository.logout()
            _uiState.update { it.copy(loggedOut = true) }
        }
    }
}
