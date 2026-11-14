package com.scorpion.controleparental

import android.Manifest
import android.app.AlertDialog
import android.content.ComponentName
import android.content.Intent
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.view.View
import android.view.inputmethod.InputMethodManager
import android.widget.EditText
import android.widget.Toast
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.lifecycle.lifecycleScope
import com.scorpion.controleparental.accessibility.SiteAccessibilityService
import com.scorpion.controleparental.auth.AuthApiClient
import com.scorpion.controleparental.auth.AuthRequest
import com.scorpion.controleparental.auth.DevicePrefs
import com.scorpion.controleparental.databinding.ActivityMainBinding
import com.scorpion.controleparental.logs.NotificationLogStore
import com.scorpion.controleparental.logs.SmsLogStore
import com.scorpion.controleparental.rules.RulesRepository
import com.scorpion.controleparental.status.PermissionStatus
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
        // NÃO ALTERAR: deve abrir a SignatureActivity (tela de assinatura digital).
        // Não trocar de volta para BlankActivity (tela antiga em branco, sem uso).
        binding.buttonContinueSubscription.setOnClickListener {
            startActivity(Intent(this, SignatureActivity::class.java))
        }

        renderState()
    }

    override fun onResume() {
        super.onResume()
        renderState()
    }

    private fun renderState() {
        val loggedIn = prefs.isLoggedIn()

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
        binding.buttonContinueSubscription.isEnabled = PermissionStatus.allGranted(this)
        if (attemptsLeft > 0) {
            binding.root.postDelayed({ refreshStatusesWithRetry(attemptsLeft - 1) }, 800)
        }
    }

    private fun renderAccessibilityStatus() {
        val active = PermissionStatus.accessibilityEnabled(this)
        binding.textAccessibilityStatus.text = getString(
            if (active) R.string.accessibility_status_active else R.string.accessibility_status_inactive
        )
        binding.buttonEnableAccessibility.visibility = if (active) View.GONE else View.VISIBLE
    }

    private fun renderSmsStatus() {
        val active = PermissionStatus.smsGranted(this)
        binding.textSmsStatus.text = getString(
            if (active) R.string.sms_status_active else R.string.sms_status_inactive
        )
        binding.buttonEnableSms.visibility = if (active) View.GONE else View.VISIBLE
    }

    private fun renderNotificationAccessStatus() {
        val active = PermissionStatus.notificationsEnabled(this)
        binding.textNotificationAccessStatus.text = getString(
            if (active) R.string.notification_access_status_active else R.string.notification_access_status_inactive
        )
        binding.buttonEnableNotificationAccess.visibility = if (active) View.GONE else View.VISIBLE
    }

    /**
     * Tenta abrir a tela de ativação do NOSSO serviço de acessibilidade
     * diretamente, em vez da lista geral (onde a pessoa teria que saber
     * entrar em "Aplicativos instalados" e procurar o app). Em camadas,
     * da mais precisa pra mais genérica — nunca pior que abrir a tela geral:
     * 1) Android 14+: API oficial do sistema, sempre funciona.
     * 2) Versões mais antigas: truque não documentado (funciona na maioria
     *    dos aparelhos, mas não é garantido por fabricante).
     * 3) Se nada der certo: tela geral de Acessibilidade (comportamento
     *    original, sempre disponível).
     */
    private fun openAccessibilitySettings() {
        val componentName = ComponentName(this, SiteAccessibilityService::class.java)

        if (Build.VERSION.SDK_INT >= 34) {
            try {
                // Ação oficial (Android 14+), mas ainda não exposta como
                // constante no SDK usado para compilar — string literal do
                // próprio android.provider.Settings.
                val intent = Intent("android.settings.ACCESSIBILITY_DETAILS_SETTINGS").apply {
                    putExtra(Intent.EXTRA_COMPONENT_NAME, componentName)
                }
                startActivity(intent)
                return
            } catch (e: Exception) {
                // aparelho diz suportar a API mas recusou — tenta o próximo nível
            }
        }

        try {
            val intent = Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS).apply {
                putExtra(":settings:fragment_args_key", componentName.flattenToString())
                putExtra(
                    ":settings:show_fragment_args",
                    Bundle().apply {
                        putString(":settings:fragment_args_key", componentName.flattenToString())
                    }
                )
            }
            startActivity(intent)
        } catch (e: Exception) {
            startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
        }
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
                hideKeyboard()
                renderState()
            } catch (e: Exception) {
                showError(getString(R.string.error_auth_failed, errorMessageFor(e)))
            } finally {
                setAuthButtonsEnabled(true)
            }
        }
    }

    private fun hideKeyboard() {
        val imm = getSystemService(INPUT_METHOD_SERVICE) as InputMethodManager
        imm.hideSoftInputFromWindow(binding.root.windowToken, 0)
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
