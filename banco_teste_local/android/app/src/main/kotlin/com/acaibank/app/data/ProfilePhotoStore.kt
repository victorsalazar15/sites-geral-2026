package com.acaibank.app.data

import android.content.Context
import android.net.Uri
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.intPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map
import java.io.File

private val Context.profilePhotoDataStore by preferencesDataStore(name = "acaibank_profile_photo_prefs")

class ProfilePhotoStore(private val context: Context) {

    private val versionKey = intPreferencesKey("photo_version")

    val versionFlow: Flow<Int> = context.profilePhotoDataStore.data.map { it[versionKey] ?: 0 }

    fun photoFile(): File = File(context.filesDir, "profile_photo.jpg")

    suspend fun savePhotoFromUri(uri: Uri) {
        val bytes = context.contentResolver.openInputStream(uri)?.use { it.readBytes() } ?: return
        photoFile().writeBytes(bytes)
        context.profilePhotoDataStore.edit { prefs ->
            prefs[versionKey] = (prefs[versionKey] ?: 0) + 1
        }
    }

    suspend fun clear() {
        photoFile().delete()
        context.profilePhotoDataStore.edit { it.remove(versionKey) }
    }
}
