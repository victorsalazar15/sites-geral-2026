package com.acaibank.app.data.remote.dto

import kotlinx.serialization.Serializable

@Serializable
data class RegisterRequest(
    val name: String,
    val email: String,
    val password: String,
    val referral_code: String? = null,
)

@Serializable
data class UserResponse(
    val id: Int,
    val name: String,
    val email: String,
    val created_at: String,
)

@Serializable
data class TokenResponse(
    val access_token: String,
    val token_type: String,
)

@Serializable
data class AccountResponse(
    val id: Int,
    val account_number: String,
    val balance: String,
    val created_at: String,
    val owner_name: String,
    val agencia: String = "0001",
)

@Serializable
data class TransferRequest(
    val to_account_number: String,
    val amount: String,
    val description: String? = null,
    val recipient_name: String? = null,
)

@Serializable
data class TransactionResponse(
    val id: Int,
    val from_account_id: Int?,
    val to_account_id: Int?,
    val amount: String,
    val type: String,
    val description: String?,
    val created_at: String,
    val counterparty_name: String,
)

@Serializable
data class ApiErrorBody(
    val detail: String? = null,
)

fun TransactionResponse.isCreditFor(accountId: Int): Boolean =
    if (type == "admin_adjustment") {
        (amount.toDoubleOrNull() ?: 0.0) >= 0.0
    } else {
        to_account_id == accountId
    }
