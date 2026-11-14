package com.acaibank.app.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Fingerprint
import androidx.compose.material3.Button
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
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
import com.acaibank.app.ui.theme.AcaiPurpleLight
import com.acaibank.app.viewmodel.SecuritySetupStep
import com.acaibank.app.viewmodel.SecuritySetupViewModel

@Composable
fun SecuritySetupScreen(onSetupComplete: () -> Unit) {
    val viewModel = rememberBankViewModel { SecuritySetupViewModel(it) }
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()
    val context = LocalContext.current

    LaunchedEffect(Unit) {
        viewModel.setBiometricAvailable(BiometricUtil.isAvailable(context))
    }

    LaunchedEffect(uiState.finished) {
        if (uiState.finished) onSetupComplete()
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        when (uiState.step) {
            SecuritySetupStep.CREATE_PIN -> {
                Text("Crie um PIN", style = MaterialTheme.typography.headlineMedium)
                Text(
                    "Use esse PIN de 4 dígitos para desbloquear o app rapidamente.",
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
                    modifier = Modifier.padding(top = 40.dp),
                )
            }
            SecuritySetupStep.CONFIRM_PIN -> {
                Text("Confirme seu PIN", style = MaterialTheme.typography.headlineMedium)
                Text(
                    "Digite novamente os mesmos 4 dígitos.",
                    style = MaterialTheme.typography.bodyLarge,
                    modifier = Modifier.padding(top = 8.dp, bottom = 32.dp),
                )
                PinDots(length = 4, filled = uiState.confirmPin.length)
                uiState.error?.let {
                    Text(text = it, color = AcaiDanger, modifier = Modifier.padding(top = 16.dp))
                }
                NumericKeypad(
                    onDigit = viewModel::onDigit,
                    onBackspace = viewModel::onBackspace,
                    modifier = Modifier.padding(top = 40.dp),
                )
            }
            SecuritySetupStep.OFFER_BIOMETRIC -> {
                Icon(
                    imageVector = Icons.Filled.Fingerprint,
                    contentDescription = null,
                    tint = AcaiPurpleLight,
                    modifier = Modifier.padding(bottom = 16.dp),
                )
                Text("Ativar desbloqueio por digital?", style = MaterialTheme.typography.headlineMedium)
                Text(
                    "Assim você não precisa digitar o PIN toda vez — o PIN continua funcionando como alternativa.",
                    style = MaterialTheme.typography.bodyLarge,
                    modifier = Modifier.padding(top = 8.dp, bottom = 32.dp),
                )
                Button(
                    onClick = {
                        val activity = context as FragmentActivity
                        BiometricUtil.showPrompt(
                            activity = activity,
                            title = "Ativar digital",
                            subtitle = "Confirme sua digital para ativar o desbloqueio rápido",
                            onSuccess = viewModel::onBiometricEnabled,
                        )
                    },
                    modifier = Modifier.fillMaxWidth(),
                ) {
                    Text("Ativar digital")
                }
                TextButton(onClick = viewModel::onSkip, modifier = Modifier.padding(top = 8.dp)) {
                    Text("Agora não")
                }
            }
        }

        if (uiState.step != SecuritySetupStep.OFFER_BIOMETRIC) {
            OutlinedButton(onClick = viewModel::onSkip, modifier = Modifier.padding(top = 32.dp)) {
                Text("Pular por agora")
            }
        }
    }
}
