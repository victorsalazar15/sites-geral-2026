package com.confiaro.assinador

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import androidx.compose.runtime.getValue
import androidx.compose.runtime.collectAsState
import androidx.core.splashscreen.SplashScreen.Companion.installSplashScreen
import com.confiaro.assinador.ui.MainScreen
import com.confiaro.assinador.ui.theme.AssinadorTheme

class MainActivity : ComponentActivity() {

    private val viewModel: MainViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        installSplashScreen()
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()

        setContent {
            val uiState by viewModel.uiState.collectAsState()

            AssinadorTheme {
                MainScreen(
                    uiState = uiState,
                    onPrimaryAction = { onPrimaryAction(uiState) },
                    onOpenSettings = { startActivity(viewModel.settingsIntent()) },
                )
            }
        }
    }

    override fun onResume() {
        super.onResume()
        viewModel.refresh()
    }

    private fun onPrimaryAction(uiState: UiState) {
        when (uiState) {
            is UiState.NotInstalled, is UiState.Error, is UiState.UpdateAvailable -> viewModel.startDownloadAndInstall()
            is UiState.Installed -> viewModel.openModule()
            else -> Unit
        }
    }
}
