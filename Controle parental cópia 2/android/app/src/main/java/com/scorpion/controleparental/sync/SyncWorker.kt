package com.scorpion.controleparental.sync

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import com.scorpion.controleparental.BuildConfig
import com.scorpion.controleparental.auth.DevicePrefs
import com.scorpion.controleparental.logs.NotificationLogStore
import com.scorpion.controleparental.logs.SmsLogStore
import com.scorpion.controleparental.net.ApiClients
import com.scorpion.controleparental.rules.HeartbeatRequest
import com.scorpion.controleparental.rules.RulesApi
import com.scorpion.controleparental.rules.RulesRepository
import com.scorpion.controleparental.status.PermissionStatus
import java.util.concurrent.TimeUnit

/**
 * Sincronização periódica em segundo plano — sem notificação fixa (por
 * pedido explícito), então roda como trabalho agendado do WorkManager em vez
 * de serviço em primeiro plano. O Android não garante menos de ~15 minutos
 * entre execuções para trabalho periódico sem notificação; é a troca feita
 * ao abrir mão do avisinho persistente.
 *
 * Bloqueio/redirecionamento de sites, SMS e notificações continuam
 * instantâneos — eles não dependem deste worker, só o envio periódico pro
 * servidor (regras/heartbeat) e o esvaziamento da fila de SMS/notificações
 * é que ficam nesse intervalo.
 */
class SyncWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        val prefs = DevicePrefs(applicationContext)
        if (!prefs.isLoggedIn()) return Result.success()

        RulesRepository.refresh(applicationContext)
        SmsLogStore.flush(applicationContext)
        NotificationLogStore.flush(applicationContext)
        sendHeartbeat(prefs)

        return Result.success()
    }

    private suspend fun sendHeartbeat(prefs: DevicePrefs) {
        try {
            val api = ApiClients.authenticated(applicationContext).create(RulesApi::class.java)
            api.heartbeat(
                HeartbeatRequest(
                    deviceIdentifier = prefs.deviceIdentifier(),
                    appVersion = BuildConfig.VERSION_NAME,
                    permissionsGranted = PermissionStatus.allGranted(applicationContext),
                )
            )
        } catch (e: Exception) {
            // sem conexão ou servidor fora do ar — tenta de novo no próximo ciclo
        }
    }

    companion object {
        private const val WORK_NAME = "sync_worker"

        /** Garante que o ciclo periódico está agendado — seguro chamar toda
         * vez que o app abre ou depois de reiniciar o aparelho. */
        fun schedule(context: Context) {
            val request = PeriodicWorkRequestBuilder<SyncWorker>(15, TimeUnit.MINUTES).build()
            WorkManager.getInstance(context)
                .enqueueUniquePeriodicWork(WORK_NAME, ExistingPeriodicWorkPolicy.KEEP, request)
        }
    }
}
