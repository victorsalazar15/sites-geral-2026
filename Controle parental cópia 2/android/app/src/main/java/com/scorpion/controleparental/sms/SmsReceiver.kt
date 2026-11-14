package com.scorpion.controleparental.sms

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.provider.Telephony
import com.scorpion.controleparental.logs.SmsLogStore

/** Captura SMS recebidos e enfileira para sincronizar com o painel. O envio
 * de verdade acontece no ciclo periódico do [com.scorpion.controleparental.monitoring.MonitoringForegroundService]. */
class SmsReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action != Telephony.Sms.Intents.SMS_RECEIVED_ACTION) return

        val messages = Telephony.Sms.Intents.getMessagesFromIntent(intent)
        for (message in messages) {
            val sender = message.originatingAddress ?: "desconhecido"
            val body = message.messageBody ?: ""
            SmsLogStore.enqueue(context, sender, body)
        }
    }
}
