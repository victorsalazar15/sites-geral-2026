package com.acaibank.app.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.acaibank.app.data.BankRepository
import com.acaibank.app.data.remote.dto.AccountResponse
import com.acaibank.app.data.remote.dto.TransactionResponse
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class AccountDetailUiState(
    val isLoading: Boolean = true,
    val account: AccountResponse? = null,
    val transactions: List<TransactionResponse> = emptyList(),
    val searchQuery: String = "",
    val error: String? = null,
) {
    val filteredTransactions: List<TransactionResponse>
        get() {
            if (searchQuery.isBlank()) return transactions
            val query = searchQuery.trim().lowercase()
            return transactions.filter { transaction ->
                val isCredit = if (transaction.type == "admin_adjustment") {
                    (transaction.amount.toDoubleOrNull() ?: 0.0) >= 0.0
                } else {
                    transaction.to_account_id == account?.id
                }
                val label = when {
                    transaction.type == "admin_adjustment" -> "ajuste administrativo"
                    isCredit -> "recebido"
                    else -> "enviado"
                }
                "$label ${transaction.description.orEmpty()}".lowercase().contains(query)
            }
        }
}

class AccountDetailViewModel(private val repository: BankRepository) : ViewModel() {

    private val _uiState = MutableStateFlow(AccountDetailUiState())
    val uiState: StateFlow<AccountDetailUiState> = _uiState.asStateFlow()

    init {
        load()
    }

    fun load() {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, error = null) }
            val accountResult = repository.getMyAccount()
            val transactionsResult = repository.getMyTransactions(limit = 100)

            accountResult.fold(
                onSuccess = { account ->
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            account = account,
                            transactions = transactionsResult.getOrDefault(emptyList()),
                        )
                    }
                },
                onFailure = { error ->
                    _uiState.update { it.copy(isLoading = false, error = error.message ?: "Não foi possível carregar o extrato") }
                },
            )
        }
    }

    fun onSearchQueryChange(query: String) {
        _uiState.update { it.copy(searchQuery = query) }
    }
}
