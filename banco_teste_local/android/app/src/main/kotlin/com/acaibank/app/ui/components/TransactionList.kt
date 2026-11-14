package com.acaibank.app.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.AccountBalance
import androidx.compose.material.icons.filled.ArrowDownward
import androidx.compose.material.icons.filled.ArrowUpward
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.acaibank.app.data.remote.dto.AccountResponse
import com.acaibank.app.data.remote.dto.TransactionResponse
import com.acaibank.app.data.remote.dto.isCreditFor
import com.acaibank.app.ui.formatCurrency
import com.acaibank.app.ui.formatDateHeader
import com.acaibank.app.ui.formatDateTime
import com.acaibank.app.ui.formatTime
import com.acaibank.app.ui.theme.AcaiDanger
import com.acaibank.app.ui.theme.AcaiPurpleLight
import com.acaibank.app.ui.theme.AcaiSuccess
import com.acaibank.app.ui.theme.AcaiTextMuted
import com.acaibank.app.ui.theme.AcaiTextPrimary

private sealed interface TransactionListEntry
private data class DateHeaderEntry(val label: String) : TransactionListEntry
private data class TransactionEntry(val transaction: TransactionResponse) : TransactionListEntry

@Composable
fun TransactionList(
    transactions: List<TransactionResponse>,
    account: AccountResponse,
    modifier: Modifier = Modifier,
    groupByDate: Boolean = false,
    onTransactionClick: (TransactionResponse) -> Unit = {},
) {
    if (transactions.isEmpty()) {
        Text(
            text = "Nenhuma transação ainda.",
            color = AcaiTextMuted,
            modifier = modifier.padding(vertical = 12.dp),
        )
        return
    }

    val entries: List<TransactionListEntry> = if (groupByDate) {
        buildList {
            var lastHeader: String? = null
            transactions.forEach { transaction ->
                val header = formatDateHeader(transaction.created_at)
                if (header != lastHeader) {
                    add(DateHeaderEntry(header))
                    lastHeader = header
                }
                add(TransactionEntry(transaction))
            }
        }
    } else {
        transactions.map { TransactionEntry(it) }
    }

    Column(modifier = modifier) {
        entries.forEach { entry ->
            when (entry) {
                is DateHeaderEntry -> {
                    Text(
                        text = entry.label,
                        style = MaterialTheme.typography.titleLarge,
                        modifier = Modifier.padding(top = 16.dp, bottom = 4.dp),
                    )
                }
                is TransactionEntry -> {
                    TransactionRow(
                        transaction = entry.transaction,
                        account = account,
                        showTime = groupByDate,
                        onClick = { onTransactionClick(entry.transaction) },
                    )
                    HorizontalDivider()
                }
            }
        }
    }
}

@Composable
private fun TransactionRow(
    transaction: TransactionResponse,
    account: AccountResponse,
    showTime: Boolean,
    onClick: () -> Unit,
) {
    val isCredit = transaction.isCreditFor(account.id)
    val typeLabel = when {
        transaction.type == "deposit" -> "Depósito"
        transaction.type == "admin_adjustment" && !isCredit -> "Ajuste administrativo"
        else -> "Pix"
    }
    val icon = if (transaction.type == "admin_adjustment" && !isCredit) Icons.Filled.AccountBalance
    else if (isCredit) Icons.Filled.ArrowDownward
    else Icons.Filled.ArrowUpward
    val timePart = if (showTime) formatTime(transaction.created_at) else formatDateTime(transaction.created_at)

    Row(
        modifier = Modifier
            .fillMaxWidth()
            .clickable(onClick = onClick)
            .padding(vertical = 10.dp),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Row(modifier = Modifier.weight(1f), verticalAlignment = Alignment.CenterVertically) {
            Box(
                modifier = Modifier
                    .size(40.dp)
                    .background(AcaiPurpleLight, CircleShape),
                contentAlignment = Alignment.Center,
            ) {
                Icon(imageVector = icon, contentDescription = null, tint = AcaiTextPrimary)
            }
            Column(modifier = Modifier.padding(start = 12.dp)) {
                Text(
                    text = transaction.counterparty_name,
                    fontWeight = FontWeight.Medium,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
                Text(
                    text = "$timePart · $typeLabel",
                    color = AcaiTextMuted,
                    style = MaterialTheme.typography.bodyMedium,
                )
            }
        }
        val absoluteAmount = kotlin.math.abs(transaction.amount.toDoubleOrNull() ?: 0.0)
        Text(
            text = (if (isCredit) "+" else "-") + formatCurrency(absoluteAmount.toString()),
            color = if (isCredit) AcaiSuccess else AcaiDanger,
            fontWeight = FontWeight.SemiBold,
            maxLines = 1,
            modifier = Modifier.padding(start = 8.dp),
        )
    }
}
