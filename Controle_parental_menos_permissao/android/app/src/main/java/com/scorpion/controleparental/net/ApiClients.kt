package com.scorpion.controleparental.net

import android.content.Context
import com.scorpion.controleparental.auth.DevicePrefs
import com.scorpion.controleparental.auth.RefreshRequest
import com.scorpion.controleparental.auth.TokenRefreshApi
import java.util.concurrent.TimeUnit
import okhttp3.Authenticator
import okhttp3.Interceptor
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.Route
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory

/** Cliente Retrofit autenticado com o token JWT da sessão. Renova sozinho
 * via refresh token quando o access token expira (resposta 401). */
object ApiClients {

    fun authenticated(context: Context): Retrofit {
        val prefs = DevicePrefs(context.applicationContext)
        val serverUrl = prefs.serverUrl()
        val baseUrl = if (serverUrl.endsWith("/")) serverUrl else "$serverUrl/"

        val authInterceptor = Interceptor { chain ->
            val token = prefs.accessToken()
            val requestBuilder = chain.request().newBuilder()
            if (!token.isNullOrEmpty()) {
                requestBuilder.addHeader("Authorization", "Bearer $token")
            }
            chain.proceed(requestBuilder.build())
        }

        val logging = HttpLoggingInterceptor().apply {
            level = HttpLoggingInterceptor.Level.BASIC
        }

        val client = OkHttpClient.Builder()
            .addInterceptor(authInterceptor)
            .addInterceptor(logging)
            .authenticator(TokenAuthenticator(prefs, baseUrl))
            .connectTimeout(15, TimeUnit.SECONDS)
            .readTimeout(15, TimeUnit.SECONDS)
            .build()

        return Retrofit.Builder()
            .baseUrl(baseUrl)
            .client(client)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
    }
}

private class TokenAuthenticator(
    private val prefs: DevicePrefs,
    private val baseUrl: String,
) : Authenticator {

    override fun authenticate(route: Route?, response: Response): Request? {
        if (responseCount(response) >= 2) return null // evita loop infinito de retry

        val refreshToken = prefs.refreshToken() ?: return null

        val refreshApi = Retrofit.Builder()
            .baseUrl(baseUrl)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
            .create(TokenRefreshApi::class.java)

        return try {
            val refreshResponse = refreshApi.refreshSync(RefreshRequest(refreshToken)).execute()
            val body = refreshResponse.body() ?: return null
            prefs.updateAccessToken(body.access, body.refresh)
            response.request.newBuilder()
                .header("Authorization", "Bearer ${body.access}")
                .build()
        } catch (e: Exception) {
            null
        }
    }

    private fun responseCount(response: Response): Int {
        var count = 1
        var prior = response.priorResponse
        while (prior != null) {
            count++
            prior = prior.priorResponse
        }
        return count
    }
}
