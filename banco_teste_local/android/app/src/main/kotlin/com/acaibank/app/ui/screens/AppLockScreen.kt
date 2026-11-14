package com.acaibank.app.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.fragment.app.FragmentActivity
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.acaibank.app.di.rememberBankViewModel
import com.acaibank.app.security.BiometricUtil
import com.acaibank.app.ui.components.NumericKeypad
import com.acaibank.app.ui.components.PinDots
import com.acaibank.app.ui.theme.AcaiDanger
import com.acaibank.app.viewmodel.AppLockViewModel

@Composable
fun AppLockScreen(onUnlocked: () -> Unit, onLoggedOut: () -> Unit) {
    val viewModel = rememberBankViewModel { AppLockViewModel(it) }
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()
    val context = LocalContext.current

    fun triggerBiometric() {
        BiometricUtil.showPrompt(
            activity = context as FragmentActivity,
            title = "AçaíBank",
            subtitle = "Use sua digital para desbloquear",
            onSuccess = viewModel::onBiometricSuccess,
        )
    }

    LaunchedEffect(uiState.biometricEnabled) {
        if (uiState.biometricEnabled) triggerBiometric()
    }

    LaunchedEffect(uiState.unlocked) {
        if (uiState.unlocked) onUnlocked()
    }

    LaunchedEffect(uiState.loggedOut) {
        if (uiState.loggedOut) onLoggedOut()
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        Text("AçaíBank", style = MaterialTheme.typography.headlineMedium)
        Text(
            "Digite seu PIN para continuar",
            style = MaterialTheme.typography.bodyLarge,
            modifier = Modifier.padding(top = 8.dp, bottom = 32.dp),
        )
        PinDots(length = 4, filled = uiState.pin.length)
        uiState.error?.let {
            Text(text = it, color = AcaiDanger, modifier = Modifier.padding(top = 16.dp))
        }
        NumericKeypad(
            onDigit = viewModel::onDigit,
            onBackspace = viewModel::onBackspace,
            onBiometricClick = if (uiState.biometricEnabled) ::triggerBiometric else null,
            modifier = Modifier.padding(top = 40.dp),
        )
        TextButton(onClick = viewModel::logout, modifier = Modifier.padding(top = 24.dp)) {
            Text("Sair da conta")
        }
    }
}
