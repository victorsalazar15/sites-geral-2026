package com.scorpion.controleparental.boot

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import com.scorpion.controleparental.auth.DevicePrefs
import com.scorpion.controleparental.sync.SyncWorker

/** Reagenda a sincronização automaticamente depois que o aparelho reinicia. */
class BootReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action != Intent.ACTION_BOOT_COMPLETED) return
        if (!DevicePrefs(context).isLoggedIn()) return

        SyncWorker.schedule(context)
    }
}
