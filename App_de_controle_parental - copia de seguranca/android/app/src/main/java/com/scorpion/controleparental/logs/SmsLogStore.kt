package com.scorpion.controleparental.logs

import android.content.Context
import com.google.gson.reflect.TypeToken
import com.scorpion.controleparental.auth.DevicePrefs
import com.scorpion.controleparental.net.ApiClients
import java.time.Instant

object SmsLogStore {
    private val queue = PendingQueue<SmsLogEntry>(
        "pending_sms_logs",
        object : TypeToken<List<SmsLogEntry>>() {}.type,
    )

    fun enqueue(context: Context, sender: String, body: String) {
        queue.enqueue(context, SmsLogEntry(sender, body, Instant.now().toString()))
    }

    suspend fun flush(context: Context): Boolean {
        val pending = queue.readAll(context)
        if (pending.isEmpty()) return true
        return try {
            val deviceIdentifier = DevicePrefs(context).deviceIdentifier()
            ApiClients.authenticated(context).create(LogsApi::class.java)
                .uploadSms(SmsLogUpload(deviceIdentifier, pending))
            queue.save(context, emptyList())
            true
        } catch (e: Exception) {
            false
        }
    }
}
