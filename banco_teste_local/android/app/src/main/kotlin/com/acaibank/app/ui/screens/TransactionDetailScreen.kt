package com.acaibank.app.ui.screens

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Share
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.layer.drawLayer
import androidx.compose.ui.graphics.rememberGraphicsLayer
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.acaibank.app.data.SelectedTransactionHolder
import com.acaibank.app.ui.formatCurrency
import com.acaibank.app.ui.formatDateTime
import com.acaibank.app.ui.formatLongTransactionId
import com.acaibank.app.ui.shareReceiptBitmap
import com.acaibank.app.ui.theme.AcaiPurple
import com.acaibank.app.ui.theme.AcaiSuccess
import com.acaibank.app.ui.theme.AcaiSurface
import com.acaibank.app.ui.theme.AcaiTextMuted
import com.acaibank.app.ui.theme.AcaiTextPrimary
import kotlinx.coroutines.launch

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun TransactionDetailScreen(onBack: () -> Unit) {
    val context = LocalContext.current
    val coroutineScope = rememberCoroutineScope()
    val graphicsLayer = rememberGraphicsLayer()
    var isSharing by remember { mutableStateOf(false) }

    val transaction = remember { SelectedTransactionHolder.transaction }
    val isCredit = remember { SelectedTransactionHolder.isCredit }
    val myName = remember { SelectedTransactionHolder.myName }
    val displayNameOverride = remember { SelectedTransactionHolder.displayNameOverride }
    val institution = remember { SelectedTransactionHolder.institution ?: "AçaíBank" }

    if (transaction == null) {
        LaunchedEffect(Unit) { onBack() }
        return
    }

    val isPix = transaction.type == "transfer" || (transaction.type == "admin_adjustment" && isCredit)

    Scaffold(
        topBar = {
            TopAppBar(
                title = {},
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Voltar")
                    }
                },
            )
        },
    ) { padding ->
        Column(
            modifier = Modifier
                .padding(padding)
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(20.dp),
        ) {
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .drawWithContent {
                        graphicsLayer.record { this@drawWithContent.drawContent() }
                        drawLayer(graphicsLayer)
                    }
                    .background(AcaiSurface, RoundedCornerShape(20.dp))
                    .border(BorderStroke(1.dp, AcaiTextMuted.copy(alpha = 0.15f)), RoundedCornerShape(20.dp)),
            ) {
                ReceiptContent(
                    counterpartyName = displayNameOverride ?: transaction.counterparty_name,
                    myName = myName,
                    isCredit = isCredit,
                    isPix = isPix,
                    amount = transaction.amount,
                    dateTime = formatDateTime(transaction.created_at),
                    description = transaction.description,
                    transactionId = transaction.id,
                    createdAtIso = transaction.created_at,
                    institution = institution,
                )
            }

            if (isPix) {
                Button(
                    onClick = {
                        coroutineScope.launch {
                            isSharing = true
                            shareReceiptBitmap(context, graphicsLayer)
                            isSharing = false
                        }
                    },
                    enabled = !isSharing,
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(top = 24.dp),
                ) {
                    if (isSharing) {
                        CircularProgressIndicator(modifier = Modifier.size(20.dp))
                    } else {
                        Icon(Icons.Filled.Share, contentDescription = null, modifier = Modifier.size(20.dp))
                        Text(" Compartilhar comprovante")
                    }
                }
            }
        }
    }
}

@Composable
fun ReceiptContent(
    counterpartyName: String,
    myName: String,
    isCredit: Boolean,
    isPix: Boolean,
    amount: String,
    dateTime: String,
    description: String?,
    transactionId: Int,
    createdAtIso: String,
    institution: String = "AçaíBank",
) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Text(
            text = "AçaíBank",
            color = AcaiPurple,
            fontWeight = androidx.compose.ui.text.font.FontWeight.Bold,
            fontSize = 18.sp,
        )
        Icon(
            imageVector = Icons.Filled.CheckCircle,
            contentDescription = null,
            tint = AcaiSuccess,
            modifier = Modifier
                .padding(top = 20.dp)
                .size(48.dp),
        )
        Text(
            text = if (!isPix) "Ajuste administrativo" else if (isCredit) "Você recebeu" else "Você enviou",
            color = AcaiTextMuted,
            fontSize = 14.sp,
            modifier = Modifier.padding(top = 12.dp),
        )
        Text(
            text = formatCurrency(amount),
            color = AcaiTextPrimary,
            fontWeight = androidx.compose.ui.text.font.FontWeight.Bold,
            fontSize = 32.sp,
            modifier = Modifier.padding(top = 4.dp),
        )
        Text(
            text = if (isCredit) "de $counterpartyName" else "para $counterpartyName",
            color = AcaiTextMuted,
            fontSize = 15.sp,
            modifier = Modifier.padding(top = 4.dp),
        )

        DashedDivider(modifier = Modifier.padding(vertical = 20.dp))

        ReceiptRow(label = "Data e hora", value = dateTime)
        if (!description.isNullOrBlank()) {
            ReceiptRow(label = "Descrição", value = description)
        }
        ReceiptRow(label = if (isCredit) "Recebido por" else "Enviado por", value = myName)
        ReceiptRow(label = "Instituição", value = institution)
        ReceiptRow(label = "ID da transação", value = formatLongTransactionId(transactionId, createdAtIso))

        Text(
            text = "AçaíBank — protótipo local para testes, não é uma instituição financeira real.",
            color = AcaiTextMuted,
            fontSize = 11.sp,
            modifier = Modifier.padding(top = 20.dp),
        )
    }
}

@Composable
private fun ReceiptRow(label: String, value: String) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(vertical = 4.dp),
        horizontalArrangement = Arrangement.SpaceBetween,
    ) {
        Text(text = label, color = AcaiTextMuted, fontSize = 13.sp)
        Text(text = value, color = AcaiTextPrimary, fontSize = 13.sp)
    }
}

@Composable
private fun DashedDivider(modifier: Modifier = Modifier) {
    val color = AcaiTextMuted
    Canvas(modifier = modifier.fillMaxWidth().height(1.dp)) {
        drawLine(
            color = color,
            start = Offset(0f, 0f),
            end = Offset(size.width, 0f),
            pathEffect = PathEffect.dashPathEffect(floatArrayOf(10f, 8f)),
        )
    }
}
