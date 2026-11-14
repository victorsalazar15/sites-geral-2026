package com.scorpion.controleparental.notifications

import android.app.Notification
import android.content.pm.PackageManager
import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification
import com.scorpion.controleparental.logs.NotificationLogStore

/**
 * Captura notificações de QUALQUER app (Gmail, WhatsApp, Telegram, SMS,
 * Instagram etc.) — é um "escutador" genérico do sistema, não uma integração
 * específica de e-mail. O conteúdo já chega descriptografado (o próprio app
 * de origem decripta antes de mostrar a notificação), então criptografia
 * ponta-a-ponta não é um obstáculo aqui.
 *
 * Notificações "fixas" (ongoing) — carregamento, mídia tocando, serviços em
 * primeiro plano — são ignoradas: não são conversas, só poluiriam o painel.
 *
 * Apps como Gmail também postam uma notificação "resumo" (ex: "4 novas
 * mensagens") quando agrupam várias mensagens — cada mensagem individual já
 * chega separadamente pelo mesmo listener, então o resumo é só ruído
 * (FLAG_GROUP_SUMMARY identifica esse tipo de notificação).
 */
class SiteNotificationListenerService : NotificationListenerService() {

    override fun onNotificationPosted(sbn: StatusBarNotification) {
        if (sbn.packageName == packageName) return // ignora notificações do próprio app
        if (sbn.packageName in IGNORED_PACKAGES) return
        if (sbn.notification.flags and Notification.FLAG_ONGOING_EVENT != 0) return
        if (sbn.notification.flags and Notification.FLAG_GROUP_SUMMARY != 0) return

        val extras = sbn.notification.extras
        val title = extras.getCharSequence(Notification.EXTRA_TITLE)?.toString().orEmpty()
        val text = (
            extras.getCharSequence(Notification.EXTRA_BIG_TEXT)
                ?: extras.getCharSequence(Notification.EXTRA_TEXT)
            )?.toString().orEmpty()
        // Alguns apps (ex: Gmail) colocam a conta/e-mail associado aqui.
        val subText = extras.getCharSequence(Notification.EXTRA_SUB_TEXT)?.toString().orEmpty()

        if (title.isBlank() && text.isBlank()) return

        NotificationLogStore.enqueue(applicationContext, resolveAppLabel(sbn.packageName), title, text, subText)
    }

    private fun resolveAppLabel(pkg: String): String {
        return try {
            val appInfo = packageManager.getApplicationInfo(pkg, 0)
            packageManager.getApplicationLabel(appInfo).toString()
        } catch (e: PackageManager.NameNotFoundException) {
            pkg
        }
    }

    companion object {
        /** Apps que só geram ruído (clima, sugestões, painéis do sistema) —
         * nunca são conversas de verdade. */
        private val IGNORED_PACKAGES = setOf(
            "android",
            "com.android.systemui",
            "com.google.android.googlequicksearchbox",
        )
    }
}
