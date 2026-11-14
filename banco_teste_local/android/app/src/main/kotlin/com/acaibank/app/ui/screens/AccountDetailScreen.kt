package com.acaibank.app.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.ArrowForward
import androidx.compose.material.icons.automirrored.filled.HelpOutline
import androidx.compose.material.icons.automirrored.filled.TrendingUp
import androidx.compose.material.icons.filled.AddCircleOutline
import androidx.compose.material.icons.filled.Assessment
import androidx.compose.material.icons.filled.AttachMoney
import androidx.compose.material.icons.filled.EventNote
import androidx.compose.material.icons.filled.Favorite
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material.icons.filled.Payment
import androidx.compose.material.icons.filled.Savings
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.acaibank.app.data.SelectedTransactionHolder
import com.acaibank.app.data.remote.dto.isCreditFor
import com.acaibank.app.di.rememberBankViewModel
import com.acaibank.app.ui.components.ListRowItem
import com.acaibank.app.ui.components.QuickActionButton
import com.acaibank.app.ui.components.QuickActionSpec
import com.acaibank.app.ui.components.TransactionList
import com.acaibank.app.ui.formatCurrency
import com.acaibank.app.ui.theme.AcaiDanger
import com.acaibank.app.ui.theme.AcaiBackground
import com.acaibank.app.ui.theme.AcaiTextMuted
import com.acaibank.app.ui.theme.AcaiTextPrimary
import com.acaibank.app.viewmodel.AccountDetailViewModel
import java.time.LocalDate
import java.time.format.TextStyle
import java.util.Locale

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AccountDetailScreen(
    onBack: () -> Unit,
    onNavigateToTransfer: () -> Unit,
    onNavigateToTransactionDetail: () -> Unit,
) {
    val viewModel = rememberBankViewModel { AccountDetailViewModel(it) }
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()
    val currentMonthName = remember {
        LocalDate.now().month.getDisplayName(TextStyle.FULL, Locale("pt", "BR"))
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = {},
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(
                            Icons.AutoMirrored.Filled.ArrowBack,
                            contentDescription = "Voltar",
                            tint = AcaiTextPrimary,
                        )
                    }
                },
                actions = {
                    IconButton(onClick = {}) {
                        Icon(
                            Icons.AutoMirrored.Filled.HelpOutline,
                            contentDescription = "Ajuda",
                            tint = AcaiTextPrimary,
                        )
                    }
                    IconButton(onClick = {}) {
                        Icon(
                            Icons.Filled.MoreVert,
                            contentDescription = "Mais opções",
                            tint = AcaiTextPrimary,
                        )
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(
                    containerColor = AcaiBackground,
                    scrolledContainerColor = AcaiBackground,
                ),
            )
        },
    ) { padding ->
        Box(modifier = Modifier.padding(padding)) {
            when {
                uiState.isLoading && uiState.account == null -> {
                    Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                        CircularProgressIndicator()
                    }
                }
                uiState.error != null && uiState.account == null -> {
                    Column(modifier = Modifier.padding(24.dp)) {
                        Text(text = uiState.error ?: "", color = AcaiDanger)
                        Button(onClick = viewModel::load, modifier = Modifier.padding(top = 12.dp)) {
                            Text("Tentar novamente")
                        }
                    }
                }
                uiState.account != null -> {
                    Column(
                        modifier = Modifier
                            .fillMaxSize()
                            .verticalScroll(rememberScrollState())
                            .padding(horizontal = 20.dp),
                    ) {
                        Text(text = "Saldo disponível", color = AcaiTextMuted, fontSize = 14.sp)
                        Text(
                            text = formatCurrency(uiState.account!!.balance),
                            fontWeight = FontWeight.Bold,
                            fontSize = 30.sp,
                            modifier = Modifier.padding(top = 4.dp, bottom = 20.dp),
                        )

                        ListRowItem(
                            icon = Icons.Filled.Savings,
                            title = "Saldo Separado",
                            trailingText = "R$ 0,00",
                        )
                        ListRowItem(
                            icon = Icons.Filled.EventNote,
                            title = "Gastos Previstos",
                            subtitle = "Programar com Seu Assistente",
                            trailingText = "R$ 0,00",
                        )
                        ListRowItem(
                            icon = Icons.AutoMirrored.Filled.TrendingUp,
                            title = "Meus investimentos",
                            subtitle = "Organize e conquiste objetivos",
                        )

                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(vertical = 16.dp),
                            horizontalArrangement = Arrangement.SpaceBetween,
                        ) {
                            accountDetailQuickActions(onNavigateToTransfer).forEach { action ->
                                QuickActionButton(icon = action.icon, label = action.label, onClick = action.onClick)
                            }
                        }

                        ListRowItem(
                            icon = Icons.Filled.Assessment,
                            title = "Resumo financeiro",
                            subtitle = "Confira a análise dos seus gastos de $currentMonthName",
                            badge = "Novo",
                        )
                        ListRowItem(
                            icon = Icons.Filled.Favorite,
                            title = "Avalie esta tela",
                        )

                        Text(
                            text = "Histórico",
                            style = MaterialTheme.typography.titleLarge,
                            modifier = Modifier.padding(top = 24.dp, bottom = 12.dp),
                        )
                        OutlinedTextField(
                            value = uiState.searchQuery,
                            onValueChange = viewModel::onSearchQueryChange,
                            placeholder = { Text("Buscar") },
                            leadingIcon = { Icon(Icons.Filled.Search, contentDescription = null) },
                            singleLine = true,
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(bottom = 12.dp),
                        )

                        TransactionList(
                            transactions = uiState.filteredTransactions,
                            account = uiState.account!!,
                            groupByDate = true,
                            modifier = Modifier.padding(bottom = 24.dp),
                            onTransactionClick = { transaction ->
                                SelectedTransactionHolder.transaction = transaction
                                SelectedTransactionHolder.isCredit = transaction.isCreditFor(uiState.account!!.id)
                                SelectedTransactionHolder.myName = uiState.account!!.owner_name
                                onNavigateToTransactionDetail()
                            },
                        )
                    }
                }
            }
        }
    }
}

private fun accountDetailQuickActions(onTransfer: () -> Unit): List<QuickActionSpec> = listOf(
    QuickActionSpec(Icons.Filled.AddCircleOutline, "Trazer dinheiro", onClick = {}),
    QuickActionSpec(Icons.AutoMirrored.Filled.ArrowForward, "Transferir", onClick = onTransfer),
    QuickActionSpec(Icons.Filled.Payment, "Pagar", onClick = {}),
    QuickActionSpec(Icons.Filled.AttachMoney, "Investir e Guardar", onClick = {}),
)
