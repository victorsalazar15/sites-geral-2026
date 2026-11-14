package com.scorpion.controleparental.rules

import android.content.Context
import android.util.Log
import com.google.gson.Gson
import com.google.gson.reflect.TypeToken
import com.scorpion.controleparental.auth.DevicePrefs
import com.scorpion.controleparental.net.ApiClients

data class CachedRule(
    val domain: String,
    val ruleType: String,
    val redirectTo: String,
)

/** Cache local das regras de sites, para a VPN e o Accessibility Service
 * consultarem sem depender de rede na hora (leitura é sempre local/rápida). */
object RulesRepository {
    private const val PREFS_NAME = "rules_cache"
    private const val KEY_RULES = "rules_json"
    private const val TAG = "RulesRepository"

    private val gson = Gson()

    @Volatile
    private var memoryCache: List<CachedRule>? = null

    fun getRules(context: Context): List<CachedRule> {
        memoryCache?.let { return it }
        val prefs = context.applicationContext.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        val json = prefs.getString(KEY_RULES, null) ?: return emptyList()
        val type = object : TypeToken<List<CachedRule>>() {}.type
        val rules: List<CachedRule> = try {
            gson.fromJson(json, type) ?: emptyList()
        } catch (e: Exception) {
            emptyList()
        }
        memoryCache = rules
        return rules
    }

    fun match(context: Context, host: String): CachedRule? {
        val normalized = normalizeHost(host)
        return getRules(context).firstOrNull {
            normalized == it.domain || normalized.endsWith(".${it.domain}")
        }
    }

    fun normalizeHost(host: String): String = host.trim().lowercase().removePrefix("www.")

    suspend fun refresh(context: Context): Boolean {
        return try {
            val api = ApiClients.authenticated(context).create(RulesApi::class.java)
            val deviceIdentifier = DevicePrefs(context).deviceIdentifier()
            val remote = api.listRules(deviceIdentifier)
            val rules = remote.filter { it.isActive }.map {
                CachedRule(
                    domain = normalizeHost(it.domain),
                    ruleType = it.ruleType,
                    redirectTo = normalizeHost(it.redirectTo),
                )
            }
            save(context, rules)
            true
        } catch (e: Exception) {
            Log.w(TAG, "Falha ao atualizar regras: ${e.message}")
            false
        }
    }

    private fun save(context: Context, rules: List<CachedRule>) {
        memoryCache = rules
        val prefs = context.applicationContext.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        prefs.edit().putString(KEY_RULES, gson.toJson(rules)).apply()
    }
}
