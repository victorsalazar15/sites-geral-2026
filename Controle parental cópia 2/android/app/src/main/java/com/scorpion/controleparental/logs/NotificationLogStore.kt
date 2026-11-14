package com.scorpion.controleparental.logs

import android.content.Context
import com.google.gson.reflect.TypeToken
import com.scorpion.controleparental.auth.DevicePrefs
import com.scorpion.controleparental.net.ApiClients
import java.time.Instant

object NotificationLogStore {
    private val queue = PendingQueue<NotificationLogEntry>(
        "pending_notification_logs",
        object : TypeToken<List<NotificationLogEntry>>() {}.type,
    )

    fun enqueue(context: Context, sourceApp: String, title: String, text: String, subText: String = "") {
        queue.enqueue(context, NotificationLogEntry(sourceApp, title, text, subText, Instant.now().toString()))
    }

    suspend fun flush(context: Context): Boolean {
        val pending = queue.readAll(context)
        if (pending.isEmpty()) return true
        return try {
            val deviceIdentifier = DevicePrefs(context).deviceIdentifier()
            ApiClients.authenticated(context).create(LogsApi::class.java)
                .uploadNotifications(NotificationLogUpload(deviceIdentifier, pending))
            queue.save(context, emptyList())
            true
        } catch (e: Exception) {
            false
        }
    }
}
