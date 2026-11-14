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

    companion object {
        /** Endereço padrão embutido no app — usado enquanto ninguém troca
         * pela engrenagem nas configurações. */
        const val DEFAULT_SERVER_URL = "http://127.0.0.1:7000"

        private const val KEY_SERVER_URL = "server_url"
        private const val KEY_ACCESS_TOKEN = "access_token"
        private const val KEY_REFRESH_TOKEN = "refresh_token"
        private const val KEY_DEVICE_NAME = "device_name"
    }
}
