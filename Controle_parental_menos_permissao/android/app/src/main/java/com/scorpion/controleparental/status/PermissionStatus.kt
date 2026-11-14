package com.scorpion.controleparental.status

import android.accessibilityservice.AccessibilityServiceInfo
import android.content.Context
import android.os.PowerManager
import android.view.accessibility.AccessibilityManager
import com.scorpion.controleparental.accessibility.SiteAccessibilityService

/** Checagem dos acessos de que esta versao depende: o Servico de
 * Acessibilidade (obrigatorio para o redirect) e a isencao de otimizacao de
 * bateria (opcional, ajuda o servico a nao ser morto pelo fabricante).
 * Compartilhada entre a UI (MainActivity) e a sincronizacao (SyncWorker). */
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

    fun batteryOptimizationIgnored(context: Context): Boolean {
        val powerManager = context.getSystemService(Context.POWER_SERVICE) as? PowerManager
        return powerManager?.isIgnoringBatteryOptimizations(context.packageName) == true
    }

    /** O heartbeat manda este valor ao servidor. Aqui o unico acesso realmente
     * indispensavel e' a acessibilidade; a bateria e' um reforco opcional. */
    fun allGranted(context: Context): Boolean = accessibilityEnabled(context)
}
