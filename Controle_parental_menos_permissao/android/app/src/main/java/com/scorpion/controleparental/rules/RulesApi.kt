package com.scorpion.controleparental.rules

import com.google.gson.annotations.SerializedName
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.POST
import retrofit2.http.Query

data class RemoteRule(
    val id: Int,
    val domain: String,
    val path: String = "",
    @SerializedName("rule_type") val ruleType: String,
    @SerializedName("redirect_to") val redirectTo: String,
    @SerializedName("redirect_to_path") val redirectToPath: String = "",
    @SerializedName("is_active") val isActive: Boolean,
)

data class HeartbeatRequest(
    @SerializedName("device_identifier") val deviceIdentifier: String,
    @SerializedName("app_version") val appVersion: String,
    @SerializedName("permissions_granted") val permissionsGranted: Boolean,
)

interface RulesApi {
    @GET("api/rules/")
    suspend fun listRules(@Query("device_identifier") deviceIdentifier: String): List<RemoteRule>

    @POST("api/heartbeat/")
    suspend fun heartbeat(@Body request: HeartbeatRequest): Map<String, String>
}
