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

class SecuritySetupViewModelTest {

    @get:Rule
    val mainDispatcherRule = MainDispatcherRule()

    private fun typePin(viewModel: SecuritySetupViewModel, pin: String) {
        pin.forEach { viewModel.onDigit(it) }
    }

    @Test
    fun `entering four digits advances from create to confirm step`() = runTest {
        val repository = mockk<BankRepository>()
        val viewModel = SecuritySetupViewModel(repository)

        typePin(viewModel, "1234")

        assertEquals(SecuritySetupStep.CONFIRM_PIN, viewModel.uiState.value.step)
    }

    @Test
    fun `matching confirmation saves the pin and offers biometric when available`() = runTest {
        val repository = mockk<BankRepository>()
        coEvery { repository.savePin("1234") } returns Unit
        val viewModel = SecuritySetupViewModel(repository)
        viewModel.setBiometricAvailable(true)

        typePin(viewModel, "1234")
        typePin(viewModel, "1234")

        val state = viewModel.uiState.value
        assertEquals(SecuritySetupStep.OFFER_BIOMETRIC, state.step)
        assertFalse(state.finished)
        coVerify { repository.savePin("1234") }
    }

    @Test
    fun `matching confirmation finishes directly when biometric is not available`() = runTest {
        val repository = mockk<BankRepository>()
        coEvery { repository.savePin("1234") } returns Unit
        val viewModel = SecuritySetupViewModel(repository)
        viewModel.setBiometricAvailable(false)

        typePin(viewModel, "1234")
        typePin(viewModel, "1234")

        assertTrue(viewModel.uiState.value.finished)
    }

    @Test
    fun `mismatched confirmation shows an error and stays on confirm step`() = runTest {
        val repository = mockk<BankRepository>()
        val viewModel = SecuritySetupViewModel(repository)

        typePin(viewModel, "1234")
        typePin(viewModel, "9999")

        val state = viewModel.uiState.value
        assertEquals(SecuritySetupStep.CONFIRM_PIN, state.step)
        assertEquals("", state.confirmPin)
        assertEquals("Os PINs não coincidem, tente de novo", state.error)
        coVerify(exactly = 0) { repository.savePin(any()) }
    }

    @Test
    fun `skip finishes the flow without saving a pin`() = runTest {
        val repository = mockk<BankRepository>()
        val viewModel = SecuritySetupViewModel(repository)

        viewModel.onSkip()

        assertTrue(viewModel.uiState.value.finished)
        coVerify(exactly = 0) { repository.savePin(any()) }
    }
}
