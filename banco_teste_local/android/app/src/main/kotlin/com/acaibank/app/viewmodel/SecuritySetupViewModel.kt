package com.acaibank.app.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.acaibank.app.data.BankRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

enum class SecuritySetupStep { CREATE_PIN, CONFIRM_PIN, OFFER_BIOMETRIC }

data class SecuritySetupUiState(
    val step: SecuritySetupStep = SecuritySetupStep.CREATE_PIN,
    val pin: String = "",
    val confirmPin: String = "",
    val error: String? = null,
    val biometricAvailable: Boolean = false,
    val finished: Boolean = false,
)

private const val PIN_LENGTH = 4

class SecuritySetupViewModel(private val repository: BankRepository) : ViewModel() {

    private val _uiState = MutableStateFlow(SecuritySetupUiState())
    val uiState: StateFlow<SecuritySetupUiState> = _uiState.asStateFlow()

    fun setBiometricAvailable(available: Boolean) {
        _uiState.update { it.copy(biometricAvailable = available) }
    }

    fun onDigit(digit: Char) {
        val state = _uiState.value
        when (state.step) {
            SecuritySetupStep.CREATE_PIN -> {
                if (state.pin.length < PIN_LENGTH) {
                    val newPin = state.pin + digit
                    _uiState.update { it.copy(pin = newPin, error = null) }
                    if (newPin.length == PIN_LENGTH) {
                        _uiState.update { it.copy(step = SecuritySetupStep.CONFIRM_PIN) }
                    }
                }
            }
            SecuritySetupStep.CONFIRM_PIN -> {
                if (state.confirmPin.length < PIN_LENGTH) {
                    val newConfirm = state.confirmPin + digit
                    _uiState.update { it.copy(confirmPin = newConfirm, error = null) }
                    if (newConfirm.length == PIN_LENGTH) {
                        confirmPin(state.pin, newConfirm)
                    }
                }
            }
            SecuritySetupStep.OFFER_BIOMETRIC -> Unit
        }
    }

    fun onBackspace() {
        val state = _uiState.value
        when (state.step) {
            SecuritySetupStep.CREATE_PIN -> _uiState.update { it.copy(pin = it.pin.dropLast(1), error = null) }
            SecuritySetupStep.CONFIRM_PIN -> _uiState.update { it.copy(confirmPin = it.confirmPin.dropLast(1), error = null) }
            SecuritySetupStep.OFFER_BIOMETRIC -> Unit
        }
    }

    private fun confirmPin(pin: String, confirmPin: String) {
        if (pin != confirmPin) {
            _uiState.update {
                it.copy(confirmPin = "", error = "Os PINs não coincidem, tente de novo")
            }
            return
        }
        viewModelScope.launch {
            repository.savePin(pin)
            _uiState.update {
                it.copy(
                    step = SecuritySetupStep.OFFER_BIOMETRIC,
                    error = null,
                    finished = !it.biometricAvailable,
                )
            }
        }
    }

    fun onBiometricEnabled() {
        viewModelScope.launch {
            repository.setBiometricEnabled(true)
            _uiState.update { it.copy(finished = true) }
        }
    }

    fun onSkip() {
        _uiState.update { it.copy(finished = true) }
    }
}
