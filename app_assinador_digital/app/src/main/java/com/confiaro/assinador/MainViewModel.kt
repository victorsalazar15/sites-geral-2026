package com.confiaro.assinador

import android.app.Application
import android.content.Intent
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.confiaro.assinador.data.InstallOutcome
import com.confiaro.assinador.data.SignerModuleRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import java.io.IOException

class MainViewModel(application: Application) : AndroidViewModel(application) {

    private val repository = SignerModuleRepository(application)

    private val _uiState = MutableStateFlow<UiState>(UiState.Checking)
    val uiState: StateFlow<UiState> = _uiState.asStateFlow()

    init {
        viewModelScope.launch {
            repository.installResult.collect { outcome ->
                _uiState.value = when (outcome) {
                    is InstallOutcome.Success -> UiState.Installed
                    is InstallOutcome.Failure -> UiState.Error(outcome.message)
                }
            }
        }
        refresh()
    }

    /** Reavalia o estado atual: já instalado (e atualizado)? falta permissão? pronto para baixar? */
    fun refresh() {
        val installedVersionCode = repository.installedVersionCode()
        if (installedVersionCode == null) {
            _uiState.value = if (!repository.canRequestPackageInstalls()) {
                UiState.NeedsPermission
            } else {
                UiState.NotInstalled
            }
            return
        }

        // Já instalado: consulta o servidor pra saber se há uma versão mais nova.
        viewModelScope.launch {
            _uiState.value = try {
                val remote = repository.fetchRemoteVersion()
                if (remote.versionCode > installedVersionCode) UiState.UpdateAvailable else UiState.Installed
            } catch (e: IOException) {
                // Sem conexão ou servidor fora do ar: não bloqueia quem já tem o módulo.
                UiState.Installed
            }
        }
    }

    fun startDownloadAndInstall() {
        if (!repository.canRequestPackageInstalls()) {
            _uiState.value = UiState.NeedsPermission
            return
        }
        viewModelScope.launch {
            _uiState.value = UiState.Downloading(0)
            try {
                val remote = repository.fetchRemoteVersion()
                val apkFile = repository.download(remote.downloadUrl) { percent ->
                    _uiState.value = UiState.Downloading(percent)
                }
                _uiState.value = UiState.Installing
                repository.install(apkFile)
                // O resultado final (sucesso/erro) chega de forma assíncrona
                // via installResult, coletado acima.
            } catch (e: IOException) {
                _uiState.value = UiState.Error(e.message ?: getApplication<Application>().getString(R.string.error_download))
            }
        }
    }

    fun settingsIntent(): Intent = repository.unknownSourcesSettingsIntent()

    fun openModule() {
        repository.launchModuleIntent()?.let { intent ->
            getApplication<Application>().startActivity(intent)
        }
    }

    override fun onCleared() {
        repository.dispose()
        super.onCleared()
    }
}
