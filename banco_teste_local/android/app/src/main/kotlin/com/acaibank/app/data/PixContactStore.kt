package com.acaibank.app.data

import android.content.Context
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map
import kotlinx.serialization.Serializable
import kotlinx.serialization.decodeFromString
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json

private val Context.pixContactsDataStore by preferencesDataStore(name = "acaibank_pix_contacts_prefs")

@Serializable
data class PixContact(
    val key: String,
    val name: String,
    val lastUsedAt: Long,
    val bankName: String = "",
    val cpf: String = "",
)

class PixContactStore(private val context: Context) {

    private val contactsKey = stringPreferencesKey("contacts_json")
    private val json = Json { ignoreUnknownKeys = true }

    val contactsFlow: Flow<List<PixContact>> = context.pixContactsDataStore.data.map { prefs ->
        decode(prefs[contactsKey]).sortedByDescending { it.lastUsedAt }
    }

    suspend fun upsertContact(key: String, name: String, bankName: String, cpf: String) {
        context.pixContactsDataStore.edit { prefs ->
            val updated = decode(prefs[contactsKey]).filterNot { it.key == key } +
                PixContact(key, name, System.currentTimeMillis(), bankName, cpf)
            prefs[contactsKey] = json.encodeToString(updated)
        }
    }

    suspend fun clear() {
        context.pixContactsDataStore.edit { it.remove(contactsKey) }
    }

    private fun decode(raw: String?): List<PixContact> {
        if (raw.isNullOrBlank()) return emptyList()
        return try {
            json.decodeFromString<List<PixContact>>(raw)
        } catch (e: Exception) {
            emptyList()
        }
    }
}
