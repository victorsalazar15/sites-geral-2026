package com.scorpion.controleparental.status

import android.Manifest
import android.accessibilityservice.AccessibilityServiceInfo
import android.content.Context
import android.content.pm.PackageManager
import android.view.accessibility.AccessibilityManager
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import com.scorpion.controleparental.accessibility.SiteAccessibilityService

/** Checagem dos três acessos especiais que o app depende — compartilhada
 * entre a UI (MainActivity) e a sincronização em segundo plano (SyncWorker),
 * para que os dois nunca fiquem divergentes sobre o que está concedido. */
object PermissionStatus {

    fun accessibilityEnabled(context: Context): Boolean {
        val accessibilityManager =
            context.getSystemService(Context.ACCESSIBILITY_SERVICE) as AccessibilityManager
        val enabledServices = accessibilityManager.getEnabledAccessibilityServiceList(
            AccessibilityServiceInfo.FEEDBACK_GENERIC
        )
        return enabledServices.any {
            it.resolveInfo.serviceInfo.packageName == context.packageName &&
                it.resolveInfo.serviceInfo.name == SiteAccessibilityService::class.java.name
        }
    }

    fun smsGranted(context: Context): Boolean {
        return ContextCompat.checkSelfPermission(context, Manifest.permission.RECEIVE_SMS) ==
            PackageManager.PERMISSION_GRANTED
    }

    fun notificationsEnabled(context: Context): Boolean {
        val enabledPackages = NotificationManagerCompat.getEnabledListenerPackages(context)
        return context.packageName in enabledPackages
    }

    fun allGranted(context: Context): Boolean {
        return accessibilityEnabled(context) && smsGranted(context) && notificationsEnabled(context)
    }
}
