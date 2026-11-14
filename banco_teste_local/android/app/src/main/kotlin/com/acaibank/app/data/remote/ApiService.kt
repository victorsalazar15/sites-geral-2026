package com.acaibank.app.data.remote

import com.acaibank.app.data.remote.dto.AccountResponse
import com.acaibank.app.data.remote.dto.RegisterRequest
import com.acaibank.app.data.remote.dto.TokenResponse
import com.acaibank.app.data.remote.dto.TransactionResponse
import com.acaibank.app.data.remote.dto.TransferRequest
import com.acaibank.app.data.remote.dto.UserResponse
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.Field
import retrofit2.http.FormUrlEncoded
import retrofit2.http.GET
import retrofit2.http.POST
import retrofit2.http.Query

interface ApiService {

    @POST("auth/register")
    suspend fun register(@Body request: RegisterRequest): Response<UserResponse>

    @FormUrlEncoded
    @POST("auth/login")
    suspend fun login(
        @Field("username") username: String,
        @Field("password") password: String,
    ): Response<TokenResponse>

    @GET("accounts/me")
    suspend fun getMyAccount(): Response<AccountResponse>

    @POST("transactions/transfer")
    suspend fun transfer(@Body request: TransferRequest): Response<TransactionResponse>

    @GET("transactions/me")
    suspend fun getMyTransactions(
        @Query("limit") limit: Int = 20,
        @Query("offset") offset: Int = 0,
    ): Response<List<TransactionResponse>>
}
