package com.acaibank.app.data

import android.content.Context
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map
import java.security.MessageDigest

private val Context.securityDataStore by preferencesDataStore(name = "acaibank_security_prefs")

class SecurityStore(private val context: Context) {

    private val pinHashKey = stringPreferencesKey("pin_hash")
    private val biometricEnabledKey = booleanPreferencesKey("biometric_enabled")

    val isConfiguredFlow: Flow<Boolean> = context.securityDataStore.data.map { it[pinHashKey] != null }
    val biometricEnabledFlow: Flow<Boolean> = context.securityDataStore.data.map { it[biometricEnabledKey] ?: false }

    suspend fun isConfigured(): Boolean = context.securityDataStore.data.first()[pinHashKey] != null

    suspend fun isBiometricEnabled(): Boolean = context.securityDataStore.data.first()[biometricEnabledKey] ?: false

    suspend fun savePin(pin: String) {
        context.securityDataStore.edit { it[pinHashKey] = hash(pin) }
    }

    suspend fun verifyPin(pin: String): Boolean {
        val storedHash = context.securityDataStore.data.first()[pinHashKey] ?: return false
        return storedHash == hash(pin)
    }

    suspend fun setBiometricEnabled(enabled: Boolean) {
        context.securityDataStore.edit { it[biometricEnabledKey] = enabled }
    }

    suspend fun clear() {
        context.securityDataStore.edit {
            it.remove(pinHashKey)
            it.remove(biometricEnabledKey)
        }
    }

    private fun hash(value: String): String {
        val digest = MessageDigest.getInstance("SHA-256").digest(value.toByteArray())
        return digest.joinToString("") { "%02x".format(it) }
    }
}
