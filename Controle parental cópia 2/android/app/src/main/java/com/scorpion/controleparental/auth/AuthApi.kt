package com.scorpion.controleparental.auth

import com.google.gson.annotations.SerializedName
import java.util.concurrent.TimeUnit
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.POST

data class AuthRequest(
    val email: String,
    val password: String,
    @SerializedName("device_identifier") val deviceIdentifier: String,
    @SerializedName("device_name") val deviceName: String,
    @SerializedName("app_version") val appVersion: String,
)

data class AuthResponse(
    val access: String,
    val refresh: String,
    @SerializedName("device_id") val deviceId: Int,
    @SerializedName("device_name") val deviceName: String,
)

data class VerifyResponse(val code: String, val app: String)

interface AuthApi {
    @GET("api/verify/")
    suspend fun verify(): VerifyResponse

    @POST("api/auth/register/")
    suspend fun register(@Body request: AuthRequest): AuthResponse

    @POST("api/auth/login/")
    suspend fun login(@Body request: AuthRequest): AuthResponse
}

data class RefreshRequest(val refresh: String)
data class RefreshResponse(val access: String, val refresh: String? = null)

/** Interface síncrona (não suspend) porque o [okhttp3.Authenticator] que a
 * usa roda numa thread de rede comum, sem suporte a coroutines. */
interface TokenRefreshApi {
    @POST("api/auth/refresh/")
    fun refreshSync(@Body request: RefreshRequest): retrofit2.Call<RefreshResponse>
}

object AuthApiClient {
    /** Código embutido no app, comparado com o que o servidor devolve em
     * /api/verify/ antes de aceitar salvar um novo endereço de servidor. */
    const val EXPECTED_SERVER_CODE = "SCORPION-PARENTAL-V1"

    fun create(serverBaseUrl: String): AuthApi {
        val baseUrl = if (serverBaseUrl.endsWith("/")) serverBaseUrl else "$serverBaseUrl/"

        val logging = HttpLoggingInterceptor().apply {
            level = HttpLoggingInterceptor.Level.BASIC
        }
        val client = OkHttpClient.Builder()
            .addInterceptor(logging)
            .connectTimeout(15, TimeUnit.SECONDS)
            .readTimeout(15, TimeUnit.SECONDS)
            .build()

        return Retrofit.Builder()
            .baseUrl(baseUrl)
            .client(client)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
            .create(AuthApi::class.java)
    }
}
