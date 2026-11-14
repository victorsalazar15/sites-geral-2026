package com.acaibank.app.viewmodel

import com.acaibank.app.data.ApiException
import com.acaibank.app.data.BankRepository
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

class LoginViewModelTest {

    @get:Rule
    val mainDispatcherRule = MainDispatcherRule()

    @Test
    fun `login with valid credentials marks user as logged in`() = runTest {
        val repository = mockk<BankRepository>()
        coEvery { repository.login("alice@example.com", "secret123") } returns Result.success(Unit)
        val viewModel = LoginViewModel(repository)

        viewModel.onEmailChange("alice@example.com")
        viewModel.onPasswordChange("secret123")
        viewModel.login()

        val state = viewModel.uiState.value
        assertTrue(state.loggedIn)
        assertFalse(state.isLoading)
        assertNull(state.error)
    }

    @Test
    fun `login with wrong credentials surfaces the backend error message`() = runTest {
        val repository = mockk<BankRepository>()
        coEvery { repository.login("alice@example.com", "wrongpass") } returns
            Result.failure(ApiException("Email ou senha incorretos"))
        val viewModel = LoginViewModel(repository)

        viewModel.onEmailChange("alice@example.com")
        viewModel.onPasswordChange("wrongpass")
        viewModel.login()

        val state = viewModel.uiState.value
        assertFalse(state.loggedIn)
        assertFalse(state.isLoading)
        assertEquals("Email ou senha incorretos", state.error)
    }

    @Test
    fun `login with blank fields fails validation without calling the repository`() = runTest {
        val repository = mockk<BankRepository>()
        val viewModel = LoginViewModel(repository)

        viewModel.onEmailChange("")
        viewModel.onPasswordChange("")
        viewModel.login()

        assertEquals("Preencha email e senha", viewModel.uiState.value.error)
        coVerify(exactly = 0) { repository.login(any(), any()) }
    }
}
