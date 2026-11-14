package com.acaibank.app.viewmodel

import com.acaibank.app.data.ApiException
import com.acaibank.app.data.BankRepository
import com.acaibank.app.data.PixTransferDraft
import com.acaibank.app.data.remote.dto.AccountResponse
import com.acaibank.app.data.remote.dto.TransactionResponse
import io.mockk.coEvery
import io.mockk.coVerify
import io.mockk.mockk
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class PixProcessingViewModelTest {

    @get:Rule
    val mainDispatcherRule = MainDispatcherRule()

    private val sampleAccount = AccountResponse(
        id = 1,
        account_number = "1111111111",
        balance = "100.00",
        created_at = "2026-07-17T12:00:00",
        owner_name = "Alice Teste",
    )
    private val sampleTransaction = TransactionResponse(
        id = 9,
        from_account_id = 1,
        to_account_id = 2,
        amount = "50.00",
        type = "transfer",
        description = null,
        created_at = "2026-07-17T12:00:00",
        counterparty_name = "Bob",
    )

    @Test
    fun `on success saves the contact and exposes the receipt`() = runTest {
        PixTransferDraft.key = "1234567890"
        PixTransferDraft.amount = "50.00"
        PixTransferDraft.recipientName = "Fernanda"
        PixTransferDraft.bankName = "Itaú"
        PixTransferDraft.cpf = "12345678900"

        val repository = mockk<BankRepository>()
        coEvery { repository.getMyAccount() } returns Result.success(sampleAccount)
        coEvery { repository.transfer("1234567890", "50.00", null, "Fernanda") } returns Result.success(sampleTransaction)
        coEvery { repository.savePixContact("1234567890", "Fernanda", "Itaú", "12345678900") } returns Unit

        val viewModel = PixProcessingViewModel(repository)
        advanceUntilIdle()

        val state = viewModel.uiState.value
        assertEquals(PixProcessingPhase.SUCCESS, state.phase)
        assertEquals("Alice Teste", state.myName)
        assertEquals("Itaú", state.bankName)
        assertEquals(sampleTransaction, state.transaction)
        coVerify { repository.savePixContact("1234567890", "Fernanda", "Itaú", "12345678900") }
    }

    @Test
    fun `on failure surfaces the backend error`() = runTest {
        PixTransferDraft.key = "0000000000"
        PixTransferDraft.amount = "10.00"
        PixTransferDraft.recipientName = "Desconhecido"
        PixTransferDraft.bankName = ""
        PixTransferDraft.cpf = ""

        val repository = mockk<BankRepository>()
        coEvery { repository.getMyAccount() } returns Result.success(sampleAccount)
        coEvery { repository.transfer("0000000000", "10.00", null, "Desconhecido") } returns
            Result.failure(ApiException("Conta 0000000000 não encontrada"))

        val viewModel = PixProcessingViewModel(repository)
        advanceUntilIdle()

        val state = viewModel.uiState.value
        assertEquals(PixProcessingPhase.ERROR, state.phase)
        assertEquals("Conta 0000000000 não encontrada", state.error)
    }
}
