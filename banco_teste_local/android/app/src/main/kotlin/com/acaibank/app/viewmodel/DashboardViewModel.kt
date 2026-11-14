package com.acaibank.app.viewmodel

import android.net.Uri
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.acaibank.app.data.BankRepository
import com.acaibank.app.data.remote.dto.AccountResponse
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.io.File

data class DashboardUiState(
    val isLoading: Boolean = true,
    val account: AccountResponse? = null,
    val error: String? = null,
    val loggedOut: Boolean = false,
    val photoVersion: Int = 0,
)

class DashboardViewModel(private val repository: BankRepository) : ViewModel() {

    private val _uiState = MutableStateFlow(DashboardUiState())
    val uiState: StateFlow<DashboardUiState> = _uiState.asStateFlow()

    val profilePhotoFile: File = repository.profilePhotoFile()

    init {
        viewModelScope.launch {
            repository.profilePhotoVersion.collect { version ->
                _uiState.update { it.copy(photoVersion = version) }
            }
        }
    }

    fun load() {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, error = null) }
            val accountResult = repository.getMyAccount()

            accountResult.fold(
                onSuccess = { account ->
                    _uiState.update { it.copy(isLoading = false, account = account) }
                },
                onFailure = { error ->
                    _uiState.update { it.copy(isLoading = false, error = error.message ?: "Não foi possível carregar sua conta") }
                },
            )
        }
    }

    fun savePhoto(uri: Uri) {
        viewModelScope.launch {
            repository.saveProfilePhoto(uri)
        }
    }

    fun logout() {
        viewModelScope.launch {
            repository.logout()
            _uiState.update { it.copy(loggedOut = true) }
        }
    }
}
