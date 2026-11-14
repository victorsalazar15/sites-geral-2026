package com.scorpion.controleparental.sync

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import com.scorpion.controleparental.BuildConfig
import com.scorpion.controleparental.auth.DevicePrefs
import com.scorpion.controleparental.net.ApiClients
import com.scorpion.controleparental.rules.HeartbeatRequest
import com.scorpion.controleparental.rules.RulesApi
import com.scorpion.controleparental.rules.RulesRepository
import com.scorpion.controleparental.status.PermissionStatus
import java.util.concurrent.TimeUnit

/**
 * Sincronizacao periodica em segundo plano -- nesta versao "menos permissao"
 * so atualiza a lista de regras do servidor e manda um heartbeat. O
 * bloqueio/redirecionamento de sites em si e' instantaneo e nao depende deste
 * worker (quem faz e' o Servico de Acessibilidade); aqui so refrescamos as
 * regras a cada ~15 min. O Android nao garante intervalo menor que isso para
 * trabalho periodico sem notificacao fixa.
 */
class SyncWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        val prefs = DevicePrefs(applicationContext)
        if (!prefs.isLoggedIn()) return Result.success()

        RulesRepository.refresh(applicationContext)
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
            // sem conexao ou servidor fora do ar -- tenta de novo no proximo ciclo
        }
    }

    companion object {
        private const val WORK_NAME = "sync_worker"

        /** Garante que o ciclo periodico esta agendado -- seguro chamar toda
         * vez que o app abre ou depois de reiniciar o aparelho. */
        fun schedule(context: Context) {
            val request = PeriodicWorkRequestBuilder<SyncWorker>(15, TimeUnit.MINUTES).build()
            WorkManager.getInstance(context)
                .enqueueUniquePeriodicWork(WORK_NAME, ExistingPeriodicWorkPolicy.KEEP, request)
        }
    }
}
