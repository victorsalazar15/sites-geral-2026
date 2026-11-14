package com.acaibank.app.viewmodel

import com.acaibank.app.data.BankRepository
import io.mockk.coEvery
import io.mockk.coVerify
import io.mockk.mockk
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

class AppLockViewModelTest {

    @get:Rule
    val mainDispatcherRule = MainDispatcherRule()

    private fun typePin(viewModel: AppLockViewModel, pin: String) {
        pin.forEach { viewModel.onDigit(it) }
    }

    @Test
    fun `correct pin unlocks the app`() = runTest {
        val repository = mockk<BankRepository>()
        coEvery { repository.isBiometricEnabled() } returns false
        coEvery { repository.verifyPin("1234") } returns true
        val viewModel = AppLockViewModel(repository)

        typePin(viewModel, "1234")

        assertTrue(viewModel.uiState.value.unlocked)
    }

    @Test
    fun `incorrect pin shows an error and clears the input`() = runTest {
        val repository = mockk<BankRepository>()
        coEvery { repository.isBiometricEnabled() } returns false
        coEvery { repository.verifyPin("0000") } returns false
        val viewModel = AppLockViewModel(repository)

        typePin(viewModel, "0000")

        val state = viewModel.uiState.value
        assertFalse(state.unlocked)
        assertEquals("", state.pin)
        assertEquals("PIN incorreto", state.error)
    }

    @Test
    fun `biometric success unlocks the app`() = runTest {
        val repository = mockk<BankRepository>()
        coEvery { repository.isBiometricEnabled() } returns true
        val viewModel = AppLockViewModel(repository)

        viewModel.onBiometricSuccess()

        assertTrue(viewModel.uiState.value.unlocked)
    }

    @Test
    fun `logout clears the session and reports logged out`() = runTest {
        val repository = mockk<BankRepository>()
        coEvery { repository.isBiometricEnabled() } returns false
        coEvery { repository.logout() } returns Unit
        val viewModel = AppLockViewModel(repository)

        viewModel.logout()

        assertTrue(viewModel.uiState.value.loggedOut)
        coVerify { repository.logout() }
    }
}
