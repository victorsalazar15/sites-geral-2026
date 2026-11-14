package com.confiaro.assinador

sealed interface UiState {
    data object Checking : UiState
    data object NotInstalled : UiState
    data object NeedsPermission : UiState
    data class Downloading(val percent: Int) : UiState
    data object Installing : UiState
    data object Installed : UiState
    data object UpdateAvailable : UiState
    data class Error(val message: String) : UiState
}
