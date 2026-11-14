package com.confiaro.assinador.ui

import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.togetherWith
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.CloudDownload
import androidx.compose.material.icons.filled.ErrorOutline
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material.icons.filled.Update
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.confiaro.assinador.R
import com.confiaro.assinador.UiState

@Composable
fun MainScreen(
    uiState: UiState,
    onPrimaryAction: () -> Unit,
    onOpenSettings: () -> Unit,
) {
    Scaffold { paddingValues ->
        Box(
            modifier = Modifier
                .fillMaxSize()
                .padding(paddingValues),
            contentAlignment = Alignment.Center,
        ) {
            AnimatedContent(
                targetState = uiState,
                transitionSpec = { fadeIn() togetherWith fadeOut() },
                label = "state-transition",
            ) { state ->
                StateContent(
                    state = state,
                    onPrimaryAction = onPrimaryAction,
                    onOpenSettings = onOpenSettings,
                )
            }
        }
    }
}

@Composable
private fun StateContent(
    state: UiState,
    onPrimaryAction: () -> Unit,
    onOpenSettings: () -> Unit,
) {
    when (state) {
        is UiState.Checking -> StatusBody(
            title = stringResource(R.string.title_checking),
            subtitle = stringResource(R.string.subtitle_checking),
        ) {
            CircularProgressIndicator()
        }

        is UiState.NotInstalled -> StatusBody(
            title = stringResource(R.string.title_not_installed),
            subtitle = stringResource(R.string.subtitle_not_installed),
            icon = Icons.Filled.CloudDownload,
        ) {
            Button(onClick = onPrimaryAction, modifier = Modifier.widthIn(min = 220.dp)) {
                Text(stringResource(R.string.button_download_install))
            }
        }

        is UiState.NeedsPermission -> StatusBody(
            title = stringResource(R.string.title_permission_needed),
            subtitle = stringResource(R.string.subtitle_permission_needed),
            icon = Icons.Filled.Lock,
        ) {
            Button(onClick = onOpenSettings, modifier = Modifier.widthIn(min = 220.dp)) {
                Text(stringResource(R.string.button_open_settings))
            }
        }

        is UiState.Downloading -> StatusBody(
            title = stringResource(R.string.title_downloading),
            subtitle = stringResource(R.string.subtitle_downloading_progress, state.percent),
        ) {
            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                LinearProgressIndicator(
                    progress = { state.percent / 100f },
                    modifier = Modifier
                        .fillMaxWidth()
                        .widthIn(max = 280.dp),
                )
            }
        }

        is UiState.Installing -> StatusBody(
            title = stringResource(R.string.title_installing),
            subtitle = stringResource(R.string.subtitle_installing),
        ) {
            CircularProgressIndicator()
        }

        is UiState.Installed -> StatusBody(
            title = stringResource(R.string.title_installed),
            subtitle = stringResource(R.string.subtitle_installed),
            icon = Icons.Filled.CheckCircle,
        ) {
            Button(onClick = onPrimaryAction, modifier = Modifier.widthIn(min = 220.dp)) {
                Text(stringResource(R.string.button_open_module))
            }
        }

        is UiState.UpdateAvailable -> StatusBody(
            title = stringResource(R.string.title_update_available),
            subtitle = stringResource(R.string.subtitle_update_available),
            icon = Icons.Filled.Update,
        ) {
            Button(onClick = onPrimaryAction, modifier = Modifier.widthIn(min = 220.dp)) {
                Text(stringResource(R.string.button_update))
            }
        }

        is UiState.Error -> StatusBody(
            title = stringResource(R.string.title_error),
            subtitle = state.message,
            icon = Icons.Filled.ErrorOutline,
        ) {
            Button(onClick = onPrimaryAction, modifier = Modifier.widthIn(min = 220.dp)) {
                Text(stringResource(R.string.button_retry))
            }
        }
    }
}

@Composable
private fun StatusBody(
    title: String,
    subtitle: String,
    icon: ImageVector? = null,
    action: @Composable () -> Unit,
) {
    Column(
        modifier = Modifier
            .widthIn(max = 420.dp)
            .padding(horizontal = 32.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        if (icon != null) {
            Surface(
                shape = MaterialTheme.shapes.large,
                color = MaterialTheme.colorScheme.primaryContainer,
            ) {
                Icon(
                    imageVector = icon,
                    contentDescription = null,
                    modifier = Modifier.padding(20.dp),
                    tint = MaterialTheme.colorScheme.onPrimaryContainer,
                )
            }
            Spacer(modifier = Modifier.height(24.dp))
        }

        Text(
            text = title,
            style = MaterialTheme.typography.headlineSmall,
            textAlign = TextAlign.Center,
        )
        Spacer(modifier = Modifier.height(8.dp))
        Text(
            text = subtitle,
            style = MaterialTheme.typography.bodyLarge,
            textAlign = TextAlign.Center,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Spacer(modifier = Modifier.height(32.dp))
        action()
    }
}
