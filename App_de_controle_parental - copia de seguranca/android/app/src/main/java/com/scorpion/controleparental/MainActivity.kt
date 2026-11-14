package com.scorpion.controleparental

import android.Manifest
import android.accessibilityservice.AccessibilityServiceInfo
import android.app.AlertDialog
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.view.View
import android.view.accessibility.AccessibilityManager
import android.widget.EditText
import android.widget.Toast
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import androidx.lifecycle.lifecycleScope
import com.scorpion.controleparental.accessibility.SiteAccessibilityService
import com.scorpion.controleparental.auth.AuthApiClient
import com.scorpion.controleparental.auth.AuthRequest
import com.scorpion.controleparental.auth.DevicePrefs
import com.scorpion.controleparental.databinding.ActivityMainBinding
import com.scorpion.controleparental.logs.NotificationLogStore
import com.scorpion.controleparental.logs.SmsLogStore
import com.scorpion.controleparental.rules.RulesRepository
import com.scorpion.controleparental.sync.SyncWorker
import kotlinx.coroutines.launch
import org.json.JSONObject
import retrofit2.HttpException

class MainActivity : AppCompatActivity() {

    private lateinit var binding: ActivityMainBinding
    private lateinit var prefs: DevicePrefs

    private val smsPermissionLauncher = registerForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions()
    ) { renderState() }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        binding = ActivityMainBinding.inflate(layoutInflater)
        setContentView(binding.root)
        prefs = DevicePrefs(this)

        binding.buttonLogin.setOnClickListener { submitAuth(isRegister = false) }
        binding.buttonCreateAccount.setOnClickListener { submitAuth(isRegister = true) }
        binding.buttonServerSettings.setOnClickListener { showServerSettingsDialog() }
        binding.buttonEnableAccessibility.setOnClickListener { openAccessibilitySettings() }
        binding.buttonEnableSms.setOnClickListener { requestSmsPermission() }
        binding.buttonEnableNotificationAccess.setOnClickListener { openNotificationListenerSettings() }

        renderState()
    }

    override fun onResume() {
        super.onResume()
        renderState()
    }

    private fun renderState() {
        val loggedIn = prefs.isLoggedIn()
        binding.buttonServerSettings.visibility = if (loggedIn) View.GONE else View.VISIBLE

        if (loggedIn) {
            binding.pairingGroup.visibility = View.GONE
            binding.statusGroup.visibility = View.VISIBLE
            binding.textStatus.text = getString(R.string.status_active, prefs.deviceName())

            SyncWorker.schedule(this)
            lifecycleScope.launch {
                RulesRepository.refresh(this@MainActivity)
                SmsLogStore.flush(this@MainActivity)
                NotificationLogStore.flush(this@MainActivity)
            }

            refreshStatusesWithRetry()
        } else {
            binding.pairingGroup.visibility = View.VISIBLE
            binding.statusGroup.visibility = View.GONE
        }
    }

    /**
     * Conceder cada permissão acontece numa tela separada do sistema; ao
     * voltar para o app, o status ainda pode não ter propagado no primeiro
     * frame, então rechecamos algumas vezes logo em seguida.
     */
    private fun refreshStatusesWithRetry(attemptsLeft: Int = 5) {
        renderAccessibilityStatus()
        renderSmsStatus()
        renderNotificationAccessStatus()
        if (attemptsLeft > 0) {
            binding.root.postDelayed({ refreshStatusesWithRetry(attemptsLeft - 1) }, 800)
        }
    }

    private fun renderAccessibilityStatus() {
        val active = isAccessibilityServiceEnabled()
        binding.textAccessibilityStatus.text = getString(
            if (active) R.string.accessibility_status_active else R.string.accessibility_status_inactive
        )
        binding.buttonEnableAccessibility.visibility = if (active) View.GONE else View.VISIBLE
    }

    private fun renderSmsStatus() {
        val active = isSmsPermissionGranted()
        binding.textSmsStatus.text = getString(
            if (active) R.string.sms_status_active else R.string.sms_status_inactive
        )
        binding.buttonEnableSms.visibility = if (active) View.GONE else View.VISIBLE
    }

    private fun renderNotificationAccessStatus() {
        val active = isNotificationListenerEnabled()
        binding.textNotificationAccessStatus.text = getString(
            if (active) R.string.notification_access_status_active else R.string.notification_access_status_inactive
        )
        binding.buttonEnableNotificationAccess.visibility = if (active) View.GONE else View.VISIBLE
    }

    private fun isAccessibilityServiceEnabled(): Boolean {
        val accessibilityManager =
            getSystemService(ACCESSIBILITY_SERVICE) as AccessibilityManager
        val enabledServices = accessibilityManager.getEnabledAccessibilityServiceList(
            AccessibilityServiceInfo.FEEDBACK_GENERIC
        )
        return enabledServices.any {
            it.resolveInfo.serviceInfo.packageName == packageName &&
                it.resolveInfo.serviceInfo.name == SiteAccessibilityService::class.java.name
        }
    }

    private fun isSmsPermissionGranted(): Boolean {
        return ContextCompat.checkSelfPermission(this, Manifest.permission.RECEIVE_SMS) ==
            PackageManager.PERMISSION_GRANTED
    }

    private fun isNotificationListenerEnabled(): Boolean {
        val enabledPackages = NotificationManagerCompat.getEnabledListenerPackages(this)
        return packageName in enabledPackages
    }

    private fun openAccessibilitySettings() {
        startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
    }

    private fun requestSmsPermission() {
        smsPermissionLauncher.launch(arrayOf(Manifest.permission.RECEIVE_SMS, Manifest.permission.READ_SMS))
    }

    private fun openNotificationListenerSettings() {
        startActivity(Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS))
    }

    /**
     * Antes de aceitar um novo endereço de servidor, confirma com
     * /api/verify/ que a URL realmente aponta para este projeto — evita que
     * alguém troque a URL nas configurações por engano (ou digite qualquer
     * coisa) e perca a conexão sem perceber, sem exigir digitar código nenhum.
     */
    private fun showServerSettingsDialog() {
        // O campo começa sempre vazio de propósito — não expõe o endereço
        // atual (padrão embutido ou já salvo) a quem abrir essa tela.
        val input = EditText(this).apply {
            hint = getString(R.string.hint_server_url)
        }
        val dialog = AlertDialog.Builder(this)
            .setTitle(R.string.server_settings_title)
            .setView(input)
            .setPositiveButton(R.string.save, null)
            .setNegativeButton(R.string.cancel, null)
            .create()

        dialog.setOnShowListener {
            dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener {
                verifyAndSaveServerUrl(input.text?.toString()?.trim().orEmpty(), dialog)
            }
        }
        dialog.show()
    }

    private fun verifyAndSaveServerUrl(url: String, dialog: AlertDialog) {
        if (url.isEmpty()) {
            dialog.dismiss()
            return
        }

        val saveButton = dialog.getButton(AlertDialog.BUTTON_POSITIVE)
        saveButton.isEnabled = false

        lifecycleScope.launch {
            val verified = try {
                AuthApiClient.create(url).verify().code == AuthApiClient.EXPECTED_SERVER_CODE
            } catch (e: Exception) {
                false
            }

            if (verified) {
                prefs.saveServerUrl(url)
                dialog.dismiss()
            } else {
                Toast.makeText(this@MainActivity, R.string.error_server_not_recognized, Toast.LENGTH_LONG).show()
                saveButton.isEnabled = true
            }
        }
    }

    private fun submitAuth(isRegister: Boolean) {
        val email = binding.inputEmail.text?.toString()?.trim().orEmpty()
        val password = binding.inputPassword.text?.toString().orEmpty()
        val serverUrl = prefs.serverUrl()

        if (email.isEmpty() || password.isEmpty()) {
            showError(getString(R.string.error_fields_required))
            return
        }

        setAuthButtonsEnabled(false)
        binding.textError.visibility = View.GONE

        lifecycleScope.launch {
            try {
                val api = AuthApiClient.create(serverUrl)
                val request = AuthRequest(
                    email = email,
                    password = password,
                    deviceIdentifier = prefs.deviceIdentifier(),
                    deviceName = "${Build.MANUFACTURER} ${Build.MODEL}",
                    appVersion = BuildConfig.VERSION_NAME,
                )
                val response = if (isRegister) api.register(request) else api.login(request)
                prefs.saveSession(response.access, response.refresh, response.deviceName)
                renderState()
            } catch (e: Exception) {
                showError(getString(R.string.error_auth_failed, errorMessageFor(e)))
            } finally {
                setAuthButtonsEnabled(true)
            }
        }
    }

    private fun setAuthButtonsEnabled(enabled: Boolean) {
        binding.buttonLogin.isEnabled = enabled
        binding.buttonCreateAccount.isEnabled = enabled
    }

    private fun errorMessageFor(e: Exception): String {
        if (e is HttpException) {
            val raw = e.response()?.errorBody()?.string()
            if (!raw.isNullOrBlank()) {
                try {
                    val json = JSONObject(raw)
                    val detail = json.optString("detail", "")
                    if (detail.isNotBlank()) return detail
                    val keys = json.keys()
                    if (keys.hasNext()) {
                        val value = json.opt(keys.next())
                        if (value is org.json.JSONArray && value.length() > 0) {
                            return value.getString(0)
                        }
                    }
                } catch (parseError: Exception) {
                    // ignora e cai no fallback abaixo
                }
            }
        }
        return e.message ?: "erro desconhecido"
    }

    private fun showError(message: String) {
        binding.textError.text = message
        binding.textError.visibility = View.VISIBLE
    }
}
