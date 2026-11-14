package com.confiaro.assinador.data

import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageInstaller
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.provider.Settings
import androidx.core.content.ContextCompat
import com.confiaro.assinador.BuildConfig
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import okhttp3.Request
import org.json.JSONObject
import java.io.File
import java.io.FileOutputStream
import java.io.IOException

/**
 * Baixa e instala o módulo de assinatura digital (um segundo app, publicado
 * separadamente) e verifica/abre esse módulo depois de instalado.
 */
class SignerModuleRepository(
    private val appContext: Context,
    private val modulePackageName: String = BuildConfig.SIGNER_MODULE_PACKAGE,
    private val versionCheckUrl: String = BuildConfig.SIGNER_MODULE_VERSION_URL,
) {
    private val httpClient = OkHttpClient()
    private val installAction = "$modulePackageName.INSTALL_STATUS.${appContext.packageName}"

    private val _installResult = MutableSharedFlow<InstallOutcome>(extraBufferCapacity = 1)
    val installResult: SharedFlow<InstallOutcome> = _installResult

    private val installReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) {
            when (val status = intent.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE)) {
                PackageInstaller.STATUS_PENDING_USER_ACTION -> {
                    @Suppress("DEPRECATION")
                    val confirmIntent = intent.getParcelableExtra(Intent.EXTRA_INTENT) as? Intent
                    confirmIntent?.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                    confirmIntent?.let { appContext.startActivity(it) }
                }
                PackageInstaller.STATUS_SUCCESS -> {
                    _installResult.tryEmit(InstallOutcome.Success)
                }
                else -> {
                    val message = intent.getStringExtra(PackageInstaller.EXTRA_STATUS_MESSAGE) ?: "status=$status"
                    _installResult.tryEmit(InstallOutcome.Failure(message))
                }
            }
        }
    }

    init {
        ContextCompat.registerReceiver(
            appContext,
            installReceiver,
            IntentFilter(installAction),
            ContextCompat.RECEIVER_NOT_EXPORTED,
        )
    }

    /** Versão instalada do módulo (versionCode), ou null se não estiver instalado. */
    fun installedVersionCode(): Long? = try {
        val info = appContext.packageManager.getPackageInfo(modulePackageName, 0)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) info.longVersionCode else @Suppress("DEPRECATION") info.versionCode.toLong()
    } catch (e: PackageManager.NameNotFoundException) {
        null
    }

    /** Consulta o servidor pela versão mais recente publicada do módulo. */
    suspend fun fetchRemoteVersion(): RemoteModuleVersion = withContext(Dispatchers.IO) {
        val request = Request.Builder().url(versionCheckUrl).build()
        httpClient.newCall(request).execute().use { response ->
            if (!response.isSuccessful) throw IOException("HTTP ${response.code}")
            val body = response.body?.string() ?: throw IOException("Resposta vazia do servidor")
            val json = JSONObject(body)
            RemoteModuleVersion(
                versionCode = json.getLong("version_code"),
                downloadUrl = json.getString("download_url"),
            )
        }
    }

    fun launchModuleIntent(): Intent? {
        // getLaunchIntentForPackage() só resolve activities com categoria LAUNCHER,
        // e o módulo não tem (fica oculto do menu). Por isso resolvemos a activity
        // de ACTION_MAIN manualmente e abrimos por componente explícito, que
        // funciona independente de categoria.
        val query = Intent(Intent.ACTION_MAIN).setPackage(modulePackageName)
        val activityInfo = appContext.packageManager
            .queryIntentActivities(query, 0)
            .firstOrNull()
            ?.activityInfo
            ?: return null

        return Intent(Intent.ACTION_MAIN)
            .setClassName(activityInfo.packageName, activityInfo.name)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    }

    fun canRequestPackageInstalls(): Boolean =
        appContext.packageManager.canRequestPackageInstalls()

    fun unknownSourcesSettingsIntent(): Intent =
        Intent(
            Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
            Uri.parse("package:${appContext.packageName}"),
        ).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)

    suspend fun download(url: String, onProgress: (Int) -> Unit): File = withContext(Dispatchers.IO) {
        val request = Request.Builder().url(url).build()
        httpClient.newCall(request).execute().use { response ->
            if (!response.isSuccessful) throw IOException("HTTP ${response.code}")
            val body = response.body ?: throw IOException("Resposta vazia do servidor")

            val downloadsDir = File(appContext.cacheDir, "downloads").apply { mkdirs() }
            val outFile = File(downloadsDir, "modulo-assinatura.apk")

            val contentLength = body.contentLength()
            var bytesRead = 0L
            var lastReportedPercent = -1

            body.byteStream().use { input ->
                FileOutputStream(outFile).use { output ->
                    val buffer = ByteArray(DOWNLOAD_BUFFER_SIZE)
                    while (true) {
                        val read = input.read(buffer)
                        if (read == -1) break
                        output.write(buffer, 0, read)
                        bytesRead += read
                        if (contentLength > 0) {
                            val percent = ((bytesRead * 100) / contentLength).toInt()
                            if (percent != lastReportedPercent) {
                                lastReportedPercent = percent
                                onProgress(percent)
                            }
                        }
                    }
                }
            }
            outFile
        }
    }

    suspend fun install(apkFile: File) = withContext(Dispatchers.IO) {
        val packageInstaller = appContext.packageManager.packageInstaller
        val params = PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL)
        params.setSize(apkFile.length())

        val sessionId = packageInstaller.createSession(params)
        val session = packageInstaller.openSession(sessionId)

        session.use { activeSession ->
            apkFile.inputStream().use { input ->
                activeSession.openWrite("module_apk", 0, apkFile.length()).use { output ->
                    input.copyTo(output)
                    activeSession.fsync(output)
                }
            }
            activeSession.commit(createStatusIntentSender(sessionId))
        }
    }

    private fun createStatusIntentSender(sessionId: Int): android.content.IntentSender {
        val intent = Intent(installAction).setPackage(appContext.packageName)
        val flags = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_MUTABLE
        } else {
            PendingIntent.FLAG_UPDATE_CURRENT
        }
        val pendingIntent = PendingIntent.getBroadcast(appContext, sessionId, intent, flags)
        return pendingIntent.intentSender
    }

    fun dispose() {
        runCatching { appContext.unregisterReceiver(installReceiver) }
    }

    private companion object {
        const val DOWNLOAD_BUFFER_SIZE = 8 * 1024
    }
}
