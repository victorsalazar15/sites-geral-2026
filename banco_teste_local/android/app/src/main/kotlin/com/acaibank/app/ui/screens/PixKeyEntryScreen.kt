package com.acaibank.app.ui.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.QrCodeScanner
import androidx.compose.material3.Button
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextField
import androidx.compose.material3.TextFieldDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.acaibank.app.data.PixContact
import com.acaibank.app.di.rememberBankViewModel
import com.acaibank.app.ui.formatPixKeyDisplay
import com.acaibank.app.ui.theme.AcaiPurple
import com.acaibank.app.ui.theme.AcaiPurpleLight
import com.acaibank.app.ui.theme.AcaiTextMuted
import com.acaibank.app.ui.theme.AcaiTextPrimary
import com.acaibank.app.viewmodel.PixContactsViewModel

@Composable
fun PixKeyEntryScreen(
    onClose: () -> Unit,
    onOpenScanner: () -> Unit,
    onContinue: (key: String, prefilledName: String?, prefilledBankName: String?, prefilledCpf: String?) -> Unit,
) {
    val viewModel = rememberBankViewModel { PixContactsViewModel(it) }
    val contacts by viewModel.contacts.collectAsStateWithLifecycle()
    var key by remember { mutableStateOf("") }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .statusBarsPadding()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 20.dp)
            .navigationBarsPadding(),
    ) {
        IconButton(onClick = onClose, modifier = Modifier.padding(top = 12.dp)) {
            Icon(Icons.Filled.Close, contentDescription = "Fechar", tint = AcaiTextPrimary)
        }

        Text(
            text = "Para quem você quer transferir?",
            color = AcaiTextPrimary,
            fontWeight = FontWeight.Bold,
            fontSize = 27.sp,
            modifier = Modifier.padding(top = 12.dp),
        )

        Text(
            text = "Insira o dado de quem vai receber",
            color = AcaiTextMuted,
            fontSize = 14.sp,
            modifier = Modifier.padding(top = 24.dp),
        )

        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(top = 4.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            TextField(
                value = key,
                onValueChange = { key = it },
                placeholder = { Text("Nome, CPF/CNPJ ou chave Pix", color = AcaiTextMuted, fontSize = 16.sp) },
                singleLine = true,
                colors = TextFieldDefaults.colors(
                    focusedContainerColor = Color.Transparent,
                    unfocusedContainerColor = Color.Transparent,
                    focusedIndicatorColor = Color.Transparent,
                    unfocusedIndicatorColor = Color.Transparent,
                    focusedTextColor = AcaiTextPrimary,
                    unfocusedTextColor = AcaiTextPrimary,
                ),
                keyboardActions = KeyboardActions(
                    onDone = { if (key.isNotBlank()) onContinue(key.trim(), null, null, null) },
                ),
                modifier = Modifier
                    .weight(1f)
                    .padding(start = 0.dp),
            )
            IconButton(onClick = onOpenScanner) {
                Icon(Icons.Filled.QrCodeScanner, contentDescription = "Ler QR code", tint = AcaiTextPrimary)
            }
        }
        HorizontalDivider()

        if (key.isNotBlank()) {
            Button(
                onClick = { onContinue(key.trim(), null, null, null) },
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(top = 20.dp),
            ) {
                Text("Continuar")
            }
        }

        if (contacts.isNotEmpty()) {
            Text(
                text = "Você sempre costuma pagar",
                color = AcaiTextMuted,
                fontSize = 14.sp,
                modifier = Modifier.padding(top = 32.dp),
            )
            LazyRow(
                modifier = Modifier.padding(top = 14.dp),
                horizontalArrangement = Arrangement.spacedBy(20.dp),
            ) {
                items(contacts.take(6)) { contact ->
                    ContactAvatarColumn(
                        contact = contact,
                        onClick = { onContinue(contact.key, contact.name, contact.bankName, contact.cpf) },
                    )
                }
            }

            Text(
                text = "Todos os seus contatos",
                color = AcaiTextMuted,
                fontSize = 14.sp,
                modifier = Modifier.padding(top = 28.dp),
            )
            Column {
                contacts.forEach { contact ->
                    ContactRow(
                        contact = contact,
                        onClick = { onContinue(contact.key, contact.name, contact.bankName, contact.cpf) },
                    )
                }
            }
        }

        Spacer(modifier = Modifier.height(24.dp))
    }
}

@Composable
private fun ContactAvatarColumn(contact: PixContact, onClick: () -> Unit) {
    Column(
        modifier = Modifier
            .width(84.dp)
            .clickable(onClick = onClick),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Box(
            modifier = Modifier
                .size(56.dp)
                .background(AcaiPurpleLight, CircleShape),
            contentAlignment = Alignment.Center,
        ) {
            Text(
                text = contactInitials(contact.name),
                color = AcaiPurple,
                fontWeight = FontWeight.Bold,
                fontSize = 16.sp,
            )
        }
        Text(
            text = contact.name,
            color = AcaiTextPrimary,
            fontSize = 13.sp,
            fontWeight = FontWeight.Medium,
            textAlign = TextAlign.Center,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
            modifier = Modifier.padding(top = 6.dp),
        )
        Text(
            text = contact.bankName.ifBlank { formatPixKeyDisplay(contact.key) },
            color = AcaiTextMuted,
            fontSize = 11.sp,
            textAlign = TextAlign.Center,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
        )
    }
}

@Composable
private fun ContactRow(contact: PixContact, onClick: () -> Unit) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .clickable(onClick = onClick)
            .padding(vertical = 10.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Box(
            modifier = Modifier
                .size(44.dp)
                .background(AcaiPurpleLight, CircleShape),
            contentAlignment = Alignment.Center,
        ) {
            Text(text = contactInitials(contact.name), color = AcaiPurple, fontWeight = FontWeight.Bold, fontSize = 14.sp)
        }
        Column(modifier = Modifier.padding(start = 14.dp)) {
            Text(text = contact.name, color = AcaiTextPrimary, style = MaterialTheme.typography.bodyLarge)
            Text(
                text = contact.bankName.ifBlank { formatPixKeyDisplay(contact.key) },
                color = AcaiTextMuted,
                style = MaterialTheme.typography.bodyMedium,
            )
        }
    }
}

private fun contactInitials(name: String): String {
    val parts = name.trim().split(" ").filter { it.isNotBlank() }
    return when {
        parts.size >= 2 -> "${parts.first().first()}${parts.last().first()}".uppercase()
        parts.size == 1 -> parts.first().take(2).uppercase()
        else -> "?"
    }
}
