package com.acaibank.app.viewmodel

import com.acaibank.app.data.ApiException
import com.acaibank.app.data.BankRepository
import com.acaibank.app.data.remote.dto.UserResponse
import io.mockk.coEvery
import io.mockk.coVerify
import io.mockk.mockk
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

class RegisterViewModelTest {

    @get:Rule
    val mainDispatcherRule = MainDispatcherRule()

    private val sampleUser = UserResponse(
        id = 1,
        name = "Alice Teste",
        email = "alice@example.com",
        created_at = "2026-07-19T12:00:00",
    )

    @Test
    fun `register with referral code passes it through and auto-logs in on success`() = runTest {
        val repository = mockk<BankRepository>()
        coEvery { repository.register("Alice Teste", "alice@example.com", "secret123", "ABC123") } returns
            Result.success(sampleUser)
        coEvery { repository.login("alice@example.com", "secret123") } returns Result.success(Unit)
        val viewModel = RegisterViewModel(repository)

        viewModel.onNameChange("Alice Teste")
        viewModel.onEmailChange("alice@example.com")
        viewModel.onPasswordChange("secret123")
        viewModel.onReferralCodeChange("ABC123")
        viewModel.register()

        val state = viewModel.uiState.value
        assertTrue(state.registered)
        assertFalse(state.isLoading)
        assertNull(state.error)
        coVerify { repository.register("Alice Teste", "alice@example.com", "secret123", "ABC123") }
    }

    @Test
    fun `register with blank referral code sends null instead of an empty string`() = runTest {
        val repository = mockk<BankRepository>()
        coEvery { repository.register("Alice Teste", "alice@example.com", "secret123", null) } returns
            Result.success(sampleUser)
        coEvery { repository.login("alice@example.com", "secret123") } returns Result.success(Unit)
        val viewModel = RegisterViewModel(repository)

        viewModel.onNameChange("Alice Teste")
        viewModel.onEmailChange("alice@example.com")
        viewModel.onPasswordChange("secret123")
        viewModel.register()

        assertTrue(viewModel.uiState.value.registered)
        coVerify { repository.register("Alice Teste", "alice@example.com", "secret123", null) }
    }

    @Test
    fun `register with existing email surfaces the backend error message`() = runTest {
        val repository = mockk<BankRepository>()
        coEvery { repository.register("Alice Teste", "alice@example.com", "secret123", null) } returns
            Result.failure(ApiException("Email já cadastrado"))
        val viewModel = RegisterViewModel(repository)

        viewModel.onNameChange("Alice Teste")
        viewModel.onEmailChange("alice@example.com")
        viewModel.onPasswordChange("secret123")
        viewModel.register()

        val state = viewModel.uiState.value
        assertFalse(state.registered)
        assertFalse(state.isLoading)
        assertEquals("Email já cadastrado", state.error)
        coVerify(exactly = 0) { repository.login(any(), any()) }
    }

    @Test
    fun `register with short password fails validation without calling the repository`() = runTest {
        val repository = mockk<BankRepository>()
        val viewModel = RegisterViewModel(repository)

        viewModel.onNameChange("Alice Teste")
        viewModel.onEmailChange("alice@example.com")
        viewModel.onPasswordChange("123")
        viewModel.register()

        assertEquals("Preencha nome, email e uma senha com 6+ caracteres", viewModel.uiState.value.error)
        coVerify(exactly = 0) { repository.register(any(), any(), any(), any()) }
    }
}
