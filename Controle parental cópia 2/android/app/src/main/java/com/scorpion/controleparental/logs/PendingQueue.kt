package com.scorpion.controleparental.logs

import android.content.Context
import com.google.gson.Gson
import java.lang.reflect.Type

/** Fila persistida em SharedPreferences para itens ainda não enviados ao
 * servidor — sobrevive a quedas de conexão e reinícios do app. */
class PendingQueue<T>(private val prefsName: String, private val itemType: Type) {
    private val gson = Gson()

    @Synchronized
    fun enqueue(context: Context, item: T) {
        val current = readAll(context).toMutableList()
        current.add(item)
        save(context, current)
    }

    @Synchronized
    fun readAll(context: Context): List<T> {
        val prefs = context.applicationContext.getSharedPreferences(prefsName, Context.MODE_PRIVATE)
        val json = prefs.getString(KEY, null) ?: return emptyList()
        return try {
            gson.fromJson<List<T>>(json, itemType) ?: emptyList()
        } catch (e: Exception) {
            emptyList()
        }
    }

    @Synchronized
    fun save(context: Context, items: List<T>) {
        val prefs = context.applicationContext.getSharedPreferences(prefsName, Context.MODE_PRIVATE)
        prefs.edit().putString(KEY, gson.toJson(items)).apply()
    }

    companion object {
        private const val KEY = "items"
    }
}
