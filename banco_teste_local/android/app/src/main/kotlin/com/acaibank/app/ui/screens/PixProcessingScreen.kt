package com.acaibank.app.ui.screens

import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Article
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.ErrorOutline
import androidx.compose.material.icons.filled.Shield
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.acaibank.app.data.PixTransferDraft
import com.acaibank.app.data.SelectedTransactionHolder
import com.acaibank.app.di.rememberBankViewModel
import com.acaibank.app.ui.formatCurrency
import com.acaibank.app.ui.theme.AcaiDanger
import com.acaibank.app.ui.theme.AcaiPurple
import com.acaibank.app.ui.theme.AcaiPurpleLight
import com.acaibank.app.ui.theme.AcaiSuccess
import com.acaibank.app.ui.theme.AcaiTextMuted
import com.acaibank.app.ui.theme.AcaiTextPrimary
import com.acaibank.app.viewmodel.PixProcessingPhase
import com.acaibank.app.viewmodel.PixProcessingViewModel

@Composable
fun PixProcessingScreen(
    onDone: () -> Unit,
    onCancel: () -> Unit,
    onOpenReceipt: () -> Unit,
) {
    val viewModel = rememberBankViewModel { PixProcessingViewModel(it) }
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()

    when (uiState.phase) {
        PixProcessingPhase.LOADING -> {
            Column(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(horizontal = 32.dp),
                verticalArrangement = androidx.compose.foundation.layout.Arrangement.Center,
            ) {
                AnimatedContent(
                    targetState = uiState.loadingText,
                    transitionSpec = { fadeIn().togetherWith(fadeOut()) },
                    label = "loadingText",
                ) { text ->
                    Text(
                        text = text,
                        color = AcaiTextPrimary,
                        fontWeight = FontWeight.Bold,
                        fontSize = 26.sp,
                    )
                }
                LinearProgressIndicator(
                    progress = { uiState.progress },
                    color = AcaiPurple,
                    trackColor = AcaiPurpleLight,
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(top = 32.dp)
                        .height(4.dp),
                )
            }
        }
        PixProcessingPhase.ERROR -> {
            Box(modifier = Modifier.fillMaxSize().padding(24.dp), contentAlignment = Alignment.Center) {
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    Icon(Icons.Filled.ErrorOutline, contentDescription = null, tint = AcaiDanger, modifier = Modifier.size(48.dp))
                    Text(
                        text = uiState.error ?: "Não foi possível concluir o Pix",
                        color = AcaiTextPrimary,
                        modifier = Modifier.padding(top = 16.dp),
                    )
                    Button(onClick = onCancel, modifier = Modifier.padding(top = 20.dp)) {
                        Text("Voltar")
                    }
                }
            }
        }
        PixProcessingPhase.SUCCESS -> {
            val transaction = uiState.transaction ?: return

            Column(
                modifier = Modifier
                    .fillMaxSize()
                    .statusBarsPadding()
                    .padding(horizontal = 20.dp),
            ) {
                IconButton(onClick = onDone, modifier = Modifier.padding(top = 12.dp)) {
                    Icon(Icons.Filled.Close, contentDescription = "Fechar", tint = AcaiTextPrimary)
                }

                SuccessGraphic(modifier = Modifier.padding(top = 8.dp))

                Text(
                    text = "Sua transferência foi concluída",
                    color = AcaiTextPrimary,
                    fontWeight = FontWeight.Bold,
                    fontSize = 24.sp,
                    modifier = Modifier.padding(top = 20.dp),
                )

                Text(
                    text = formatCurrency(transaction.amount),
                    color = AcaiTextPrimary,
                    fontWeight = FontWeight.Bold,
                    fontSize = 32.sp,
                    modifier = Modifier.padding(top = 20.dp),
                )
                Text(
                    text = "Para ${PixTransferDraft.recipientName}",
                    color = AcaiTextMuted,
                    fontSize = 15.sp,
                    modifier = Modifier.padding(top = 4.dp),
                )

                ReceiptFieldRow(label = "Instituição", value = uiState.bankName, modifier = Modifier.padding(top = 24.dp))
                ReceiptFieldRow(label = "Quando", value = "Agora")

                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(top = 24.dp)
                        .background(AcaiPurpleLight, RoundedCornerShape(16.dp))
                        .padding(20.dp),
                    horizontalArrangement = androidx.compose.foundation.layout.Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Column(modifier = Modifier.weight(1f)) {
                        Text(text = "Proteção para seu Pix", color = AcaiTextPrimary, fontWeight = FontWeight.Bold, fontSize = 15.sp)
                        Text(
                            text = "Proteja seu Pix, conta e cartão em caso de fraudes e golpes",
                            color = AcaiTextMuted,
                            fontSize = 13.sp,
                            modifier = Modifier.padding(top = 4.dp),
                        )
                    }
                    Box(
                        modifier = Modifier
                            .padding(start = 12.dp)
                            .size(48.dp)
                            .background(Color.White, CircleShape),
                        contentAlignment = Alignment.Center,
                    ) {
                        Icon(Icons.Filled.Shield, contentDescription = null, tint = AcaiPurple)
                    }
                }

                Button(
                    onClick = {
                        SelectedTransactionHolder.transaction = transaction
                        SelectedTransactionHolder.isCredit = false
                        SelectedTransactionHolder.myName = uiState.myName
                        SelectedTransactionHolder.displayNameOverride = PixTransferDraft.recipientName
                        SelectedTransactionHolder.institution = uiState.bankName
                        onOpenReceipt()
                    },
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(top = 24.dp, bottom = 24.dp),
                ) {
                    Icon(Icons.Filled.Article, contentDescription = null, modifier = Modifier.size(20.dp))
                    Text(" Abrir comprovante")
                }
            }
        }
    }
}

@Composable
private fun SuccessGraphic(modifier: Modifier = Modifier) {
    Box(modifier = modifier.size(90.dp)) {
        Box(
            modifier = Modifier
                .size(24.dp)
                .offset(x = 4.dp, y = 60.dp)
                .background(AcaiPurpleLight, CircleShape),
        )
        Box(
            modifier = Modifier
                .size(36.dp)
                .offset(x = 22.dp, y = 32.dp)
                .background(AcaiPurple.copy(alpha = 0.5f), CircleShape),
        )
        Box(
            modifier = Modifier
                .size(56.dp)
                .align(Alignment.TopEnd)
                .background(AcaiSuccess, CircleShape),
            contentAlignment = Alignment.Center,
        ) {
            Icon(Icons.Filled.Check, contentDescription = null, tint = Color.White, modifier = Modifier.size(28.dp))
        }
    }
}

@Composable
private fun ReceiptFieldRow(label: String, value: String, modifier: Modifier = Modifier) {
    Row(
        modifier = modifier
            .fillMaxWidth()
            .padding(top = 10.dp),
        horizontalArrangement = androidx.compose.foundation.layout.Arrangement.SpaceBetween,
    ) {
        Text(text = label, color = AcaiTextMuted, fontSize = 14.sp)
        Text(text = value, color = AcaiTextPrimary, fontSize = 14.sp, fontWeight = FontWeight.Medium)
    }
}
