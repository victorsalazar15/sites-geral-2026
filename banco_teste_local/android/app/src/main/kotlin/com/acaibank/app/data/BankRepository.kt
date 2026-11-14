package com.acaibank.app.data

import android.net.Uri
import com.acaibank.app.data.remote.ApiService
import com.acaibank.app.data.remote.dto.AccountResponse
import com.acaibank.app.data.remote.dto.ApiErrorBody
import com.acaibank.app.data.remote.dto.RegisterRequest
import com.acaibank.app.data.remote.dto.TransactionResponse
import com.acaibank.app.data.remote.dto.TransferRequest
import com.acaibank.app.data.remote.dto.UserResponse
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map
import kotlinx.serialization.json.Json
import retrofit2.Response
import java.io.File

private val errorJson = Json { ignoreUnknownKeys = true }

class BankRepository(
    private val apiService: ApiService,
    private val tokenStore: TokenStore,
    private val securityStore: SecurityStore,
    private val profilePhotoStore: ProfilePhotoStore,
    private val pixContactStore: PixContactStore,
) {
    val isAuthenticated: Flow<Boolean> = tokenStore.tokenFlow.map { it != null }
    val isSecurityConfiguredFlow: Flow<Boolean> = securityStore.isConfiguredFlow
    val isBiometricEnabledFlow: Flow<Boolean> = securityStore.biometricEnabledFlow
    val profilePhotoVersion: Flow<Int> = profilePhotoStore.versionFlow
    val pixContacts: Flow<List<PixContact>> = pixContactStore.contactsFlow

    suspend fun register(
        name: String,
        email: String,
        password: String,
        referralCode: String? = null,
    ): Result<UserResponse> =
        safeCall { apiService.register(RegisterRequest(name, email, password, referralCode)) }

    suspend fun login(email: String, password: String): Result<Unit> =
        safeCall { apiService.login(email, password) }.mapCatching { token ->
            tokenStore.saveToken(token.access_token)
        }

    suspend fun logout() {
        tokenStore.clear()
        securityStore.clear()
        profilePhotoStore.clear()
        pixContactStore.clear()
    }

    suspend fun savePixContact(key: String, name: String, bankName: String, cpf: String) =
        pixContactStore.upsertContact(key, name, bankName, cpf)

    fun profilePhotoFile(): File = profilePhotoStore.photoFile()

    suspend fun saveProfilePhoto(uri: Uri) = profilePhotoStore.savePhotoFromUri(uri)

    suspend fun isSecurityConfigured(): Boolean = securityStore.isConfigured()

    suspend fun isBiometricEnabled(): Boolean = securityStore.isBiometricEnabled()

    suspend fun savePin(pin: String) = securityStore.savePin(pin)

    suspend fun verifyPin(pin: String): Boolean = securityStore.verifyPin(pin)

    suspend fun setBiometricEnabled(enabled: Boolean) = securityStore.setBiometricEnabled(enabled)

    suspend fun getMyAccount(): Result<AccountResponse> = safeCall { apiService.getMyAccount() }

    suspend fun transfer(
        toAccountNumber: String,
        amount: String,
        description: String?,
        recipientName: String? = null,
    ): Result<TransactionResponse> =
        safeCall { apiService.transfer(TransferRequest(toAccountNumber, amount, description, recipientName)) }

    suspend fun getMyTransactions(limit: Int = 20, offset: Int = 0): Result<List<TransactionResponse>> =
        safeCall { apiService.getMyTransactions(limit, offset) }

    private suspend fun <T> safeCall(block: suspend () -> Response<T>): Result<T> {
        return try {
            val response = block()
            if (response.isSuccessful) {
                val body = response.body()
                if (body != null) Result.success(body) else Result.failure(ApiException("Resposta vazia do servidor"))
            } else {
                if (response.code() == 401) {
                    tokenStore.clear()
                }
                val detail = parseErrorDetail(response.errorBody()?.string())
                Result.failure(ApiException(detail ?: "Erro inesperado (${response.code()})"))
            }
        } catch (exception: Exception) {
            Result.failure(ApiException(exception.message ?: "Falha de conexão com o servidor"))
        }
    }

    private fun parseErrorDetail(raw: String?): String? {
        if (raw.isNullOrBlank()) return null
        return try {
            errorJson.decodeFromString(ApiErrorBody.serializer(), raw).detail
        } catch (e: Exception) {
            null
        }
    }
}

class ApiException(message: String) : Exception(message)
