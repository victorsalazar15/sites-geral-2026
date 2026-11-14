package com.scorpion.controleparental

import android.app.AlertDialog
import android.content.ComponentName
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.PowerManager
import android.provider.Settings
import android.view.View
import android.view.inputmethod.InputMethodManager
import android.widget.EditText
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity
import androidx.lifecycle.lifecycleScope
import com.scorpion.controleparental.accessibility.SiteAccessibilityService
import com.scorpion.controleparental.auth.AuthApiClient
import com.scorpion.controleparental.auth.AuthRequest
import com.scorpion.controleparental.auth.DevicePrefs
import com.scorpion.controleparental.databinding.ActivityMainBinding
import com.scorpion.controleparental.rules.RulesRepository
import com.scorpion.controleparental.status.PermissionStatus
import com.scorpion.controleparental.sync.SyncWorker
import kotlinx.coroutines.launch
import org.json.JSONObject
import retrofit2.HttpException

/**
 * Tela unica desta versao "menos permissao": faz login (para o servidor saber
 * quais regras enviar a este aparelho) e guia a pessoa a ligar o unico acesso
 * de que o filtro precisa, o Servico de Acessibilidade. Sem SMS, contatos,
 * notificacoes ou fluxo de assinatura.
 */
class MainActivity : AppCompatActivity() {

    private lateinit var binding: ActivityMainBinding
    private lateinit var prefs: DevicePrefs

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        binding = ActivityMainBinding.inflate(layoutInflater)
        setContentView(binding.root)
        prefs = DevicePrefs(this)

        binding.buttonLogin.setOnClickListener { submitAuth(isRegister = false) }
        binding.buttonCreateAccount.setOnClickListener { submitAuth(isRegister = true) }
        binding.buttonServerSettings.setOnClickListener { showServerSettingsDialog() }
        binding.buttonEnableAccessibility.setOnClickListener { openAccessibilitySettings() }
        binding.buttonIgnoreBatteryOptimization.setOnClickListener { requestIgnoreBatteryOptimizations() }

        renderState()
    }

    override fun onResume() {
        super.onResume()
        renderState()
    }

    private fun renderState() {
        val loggedIn = prefs.isLoggedIn()

        if (loggedIn) {
            binding.loginGroup.visibility = View.GONE
            binding.statusGroup.visibility = View.VISIBLE
            binding.textStatus.text = getString(R.string.status_active, prefs.deviceName())

            SyncWorker.schedule(this)
            lifecycleScope.launch { RulesRepository.refresh(this@MainActivity) }

            refreshStatusesWithRetry()
        } else {
            binding.loginGroup.visibility = View.VISIBLE
            binding.statusGroup.visibility = View.GONE
        }
    }

    /**
     * Conceder o acesso acontece numa tela do sistema; ao voltar, o status
     * ainda pode nao ter propagado no primeiro frame, entao rechecamos algumas
     * vezes logo em seguida.
     */
    private fun refreshStatusesWithRetry(attemptsLeft: Int = 5) {
        renderAccessibilityStatus()
        renderBatteryStatus()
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

    private fun renderBatteryStatus() {
        val ignored = PermissionStatus.batteryOptimizationIgnored(this)
        binding.textBatteryStatus.text = getString(
            if (ignored) R.string.battery_status_active else R.string.battery_status_inactive
        )
        binding.buttonIgnoreBatteryOptimization.visibility = if (ignored) View.GONE else View.VISIBLE
    }

    /**
     * Tenta abrir a tela de ativacao do NOSSO servico de acessibilidade
     * diretamente, em vez da lista geral. Em camadas, da mais precisa para a
     * mais generica -- nunca pior que abrir a tela geral de Acessibilidade.
     */
    private fun openAccessibilitySettings() {
        val componentName = ComponentName(this, SiteAccessibilityService::class.java)

        if (Build.VERSION.SDK_INT >= 34) {
            try {
                val intent = Intent("android.settings.ACCESSIBILITY_DETAILS_SETTINGS").apply {
                    putExtra(Intent.EXTRA_COMPONENT_NAME, componentName)
                }
                startActivity(intent)
                return
            } catch (e: Exception) {
                // aparelho diz suportar a API mas recusou -- tenta o proximo nivel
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

    // Alguns fabricantes (Samsung, Xiaomi, Motorola) matam apps em segundo
    // plano de um jeito que faz o servico de acessibilidade cair. Essa e' a
    // forma padrao do Android (funciona em qualquer fabricante) de pedir
    // isencao dessa restricao.
    private fun requestIgnoreBatteryOptimizations() {
        val powerManager = getSystemService(PowerManager::class.java)
        if (powerManager?.isIgnoringBatteryOptimizations(packageName) == true) return
        val intent = Intent(
            Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS,
            Uri.parse("package:$packageName")
        )
        startActivity(intent)
    }

    /**
     * Antes de aceitar um novo endereco de servidor, confirma com /api/verify/
     * que a URL aponta mesmo para este projeto -- evita trocar a URL por engano
     * e perder a conexao sem perceber.
     */
    private fun showServerSettingsDialog() {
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
