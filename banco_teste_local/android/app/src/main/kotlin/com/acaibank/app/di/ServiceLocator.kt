package com.acaibank.app.di

import android.content.Context
import com.acaibank.app.BuildConfig
import com.acaibank.app.data.BankRepository
import com.acaibank.app.data.PixContactStore
import com.acaibank.app.data.ProfilePhotoStore
import com.acaibank.app.data.SecurityStore
import com.acaibank.app.data.TokenStore
import com.acaibank.app.data.remote.ApiService
import com.acaibank.app.data.remote.AuthInterceptor
import com.jakewharton.retrofit2.converter.kotlinx.serialization.asConverterFactory
import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit

object ServiceLocator {

    @Volatile
    private var repository: BankRepository? = null

    fun provideRepository(context: Context): BankRepository {
        return repository ?: synchronized(this) {
            repository ?: buildRepository(context.applicationContext).also { repository = it }
        }
    }

    private fun buildRepository(context: Context): BankRepository {
        val tokenStore = TokenStore(context)
        val securityStore = SecurityStore(context)
        val profilePhotoStore = ProfilePhotoStore(context)
        val pixContactStore = PixContactStore(context)

        val logging = HttpLoggingInterceptor().apply { level = HttpLoggingInterceptor.Level.BASIC }
        val okHttpClient = OkHttpClient.Builder()
            .addInterceptor(AuthInterceptor(tokenStore))
            .addInterceptor(logging)
            .build()

        val json = Json { ignoreUnknownKeys = true }
        val retrofit = Retrofit.Builder()
            .baseUrl(BuildConfig.BASE_URL)
            .client(okHttpClient)
            .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
            .build()

        val apiService = retrofit.create(ApiService::class.java)
        return BankRepository(apiService, tokenStore, securityStore, profilePhotoStore, pixContactStore)
    }
}
