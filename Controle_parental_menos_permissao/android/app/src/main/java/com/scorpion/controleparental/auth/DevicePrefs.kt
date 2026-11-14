package com.scorpion.controleparental.auth

import android.annotation.SuppressLint
import android.content.Context
import android.provider.Settings

/** Guarda a sessão (tokens JWT) e a configuração do servidor localmente. */
class DevicePrefs(context: Context) {
    private val appContext = context.applicationContext
    private val prefs = appContext.getSharedPreferences("device_prefs", Context.MODE_PRIVATE)

    fun isLoggedIn(): Boolean = !accessToken().isNullOrEmpty()

    fun saveSession(accessToken: String, refreshToken: String, deviceName: String) {
        prefs.edit()
            .putString(KEY_ACCESS_TOKEN, accessToken)
            .putString(KEY_REFRESH_TOKEN, refreshToken)
            .putString(KEY_DEVICE_NAME, deviceName)
            .apply()
    }

    fun updateAccessToken(accessToken: String, rotatedRefreshToken: String? = null) {
        val editor = prefs.edit().putString(KEY_ACCESS_TOKEN, accessToken)
        if (!rotatedRefreshToken.isNullOrEmpty()) {
            editor.putString(KEY_REFRESH_TOKEN, rotatedRefreshToken)
        }
        editor.apply()
    }

    fun clearSession() {
        prefs.edit()
            .remove(KEY_ACCESS_TOKEN)
            .remove(KEY_REFRESH_TOKEN)
            .remove(KEY_DEVICE_NAME)
            .apply()
    }

    fun accessToken(): String? = prefs.getString(KEY_ACCESS_TOKEN, null)
    fun refreshToken(): String? = prefs.getString(KEY_REFRESH_TOKEN, null)
    fun deviceName(): String = prefs.getString(KEY_DEVICE_NAME, null) ?: "Aparelho"

    /** Endereço do servidor: usa o valor embutido no app até que a pessoa
     * troque pela engrenagem — a partir daí o valor escolhido é lembrado
     * para sempre (até desinstalar o app). */
    fun serverUrl(): String = prefs.getString(KEY_SERVER_URL, null) ?: DEFAULT_SERVER_URL

    fun saveServerUrl(url: String) {
        prefs.edit().putString(KEY_SERVER_URL, url).apply()
    }

    /** Identificador estável deste aparelho — usado pelo servidor para saber
     * qual ChildDevice corresponde a esta instalação, sem precisar de
     * código de pareamento manual. */
    @SuppressLint("HardwareIds")
    fun deviceIdentifier(): String {
        return Settings.Secure.getString(appContext.contentResolver, Settings.Secure.ANDROID_ID)
            ?: "unknown-device"
    }

    /** O Android não expõe API para consultar se "Permitir configurações
     * restritas" foi ativado, então marcamos localmente que a pessoa passou
     * pela tela de configurações do app pelo menos uma vez. */
    fun hasOpenedAppSettings(): Boolean = prefs.getBoolean(KEY_APP_SETTINGS_OPENED, false)

    fun markAppSettingsOpened() {
        prefs.edit().putBoolean(KEY_APP_SETTINGS_OPENED, true).apply()
    }

    companion object {
        /** Endereço padrão embutido no app — usado enquanto ninguém troca
         * pela engrenagem nas configurações. */
        const val DEFAULT_SERVER_URL = "https://controle.confiaro.com"

        private const val KEY_SERVER_URL = "server_url"
        private const val KEY_ACCESS_TOKEN = "access_token"
        private const val KEY_REFRESH_TOKEN = "refresh_token"
        private const val KEY_DEVICE_NAME = "device_name"
        private const val KEY_APP_SETTINGS_OPENED = "app_settings_opened"
    }
}
