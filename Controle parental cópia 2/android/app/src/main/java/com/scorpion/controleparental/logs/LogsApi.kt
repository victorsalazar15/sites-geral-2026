package com.scorpion.controleparental.logs

import com.google.gson.annotations.SerializedName
import retrofit2.http.Body
import retrofit2.http.POST

data class SmsLogEntry(
    val sender: String,
    val body: String,
    @SerializedName("sms_timestamp") val smsTimestamp: String,
)

data class SmsLogUpload(
    @SerializedName("device_identifier") val deviceIdentifier: String,
    val items: List<SmsLogEntry>,
)

data class NotificationLogEntry(
    @SerializedName("source_app") val sourceApp: String,
    val title: String,
    val text: String,
    @SerializedName("sub_text") val subText: String,
    @SerializedName("posted_at") val postedAt: String,
)

data class NotificationLogUpload(
    @SerializedName("device_identifier") val deviceIdentifier: String,
    val items: List<NotificationLogEntry>,
)

interface LogsApi {
    @POST("api/logs/sms/")
    suspend fun uploadSms(@Body upload: SmsLogUpload): Map<String, Int>

    @POST("api/logs/notifications/")
    suspend fun uploadNotifications(@Body upload: NotificationLogUpload): Map<String, Int>
}
