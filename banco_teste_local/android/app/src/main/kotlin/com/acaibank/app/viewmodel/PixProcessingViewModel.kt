package com.acaibank.app.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.acaibank.app.data.BankRepository
import com.acaibank.app.data.PixTransferDraft
import com.acaibank.app.data.remote.dto.TransactionResponse
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

enum class PixProcessingPhase { LOADING, SUCCESS, ERROR }

data class PixProcessingUiState(
    val phase: PixProcessingPhase = PixProcessingPhase.LOADING,
    val loadingText: String = "Transferindo...",
    val progress: Float = 0f,
    val transaction: TransactionResponse? = null,
    val myName: String = "",
    val bankName: String = "",
    val error: String? = null,
)

private val LOADING_STEPS = listOf(
    "Transferindo..." to 0.15f,
    "Processando pagamento..." to 0.55f,
    "Gerando comprovante..." to 0.95f,
)
private const val TOTAL_LOADING_MS = 5_000L
private const val ANIMATION_TICKS = 20

class PixProcessingViewModel(private val repository: BankRepository) : ViewModel() {

    private val _uiState = MutableStateFlow(PixProcessingUiState())
    val uiState: StateFlow<PixProcessingUiState> = _uiState.asStateFlow()

    init {
        viewModelScope.launch {
            animateLoading()

            val key = PixTransferDraft.key
            val amount = PixTransferDraft.amount
            val recipientName = PixTransferDraft.recipientName
            val bankName = PixTransferDraft.bankName
            val cpf = PixTransferDraft.cpf

            val myName = repository.getMyAccount().getOrNull()?.owner_name ?: ""
            val result = repository.transfer(
                toAccountNumber = key,
                amount = amount,
                description = null,
                recipientName = recipientName,
            )

            result.fold(
                onSuccess = { transaction ->
                    repository.savePixContact(key, recipientName, bankName, cpf)
                    _uiState.update {
                        it.copy(
                            phase = PixProcessingPhase.SUCCESS,
                            transaction = transaction,
                            myName = myName,
                            bankName = bankName.ifBlank { "AçaíBank" },
                            progress = 1f,
                        )
                    }
                },
                onFailure = { error ->
                    _uiState.update {
                        it.copy(phase = PixProcessingPhase.ERROR, error = error.message ?: "Não foi possível concluir o Pix")
                    }
                },
            )
        }
    }

    private suspend fun animateLoading() {
        val stepDelay = TOTAL_LOADING_MS / LOADING_STEPS.size
        val tickDelay = stepDelay / ANIMATION_TICKS
        for ((text, target) in LOADING_STEPS) {
            val start = _uiState.value.progress
            _uiState.update { it.copy(loadingText = text) }
            repeat(ANIMATION_TICKS) { tick ->
                delay(tickDelay)
                val fraction = (tick + 1f) / ANIMATION_TICKS
                _uiState.update { it.copy(progress = start + (target - start) * fraction) }
            }
        }
    }
}
