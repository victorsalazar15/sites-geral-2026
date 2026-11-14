package com.scorpion.controleparental.rules

import android.content.Context
import android.util.Log
import com.google.gson.Gson
import com.google.gson.reflect.TypeToken
import com.scorpion.controleparental.auth.DevicePrefs
import com.scorpion.controleparental.net.ApiClients

data class CachedRule(
    val domain: String,
    val path: String = "",
    val ruleType: String,
    val redirectTo: String,
    val redirectToPath: String = "",
)

/** Cache local das regras de sites, para a VPN e o Accessibility Service
 * consultarem sem depender de rede na hora (leitura é sempre local/rápida). */
object RulesRepository {
    private const val PREFS_NAME = "rules_cache"
    // v2: CachedRule ganhou path/redirectToPath. Gson desserializa o cache
    // antigo sem invocar o construtor (usa reflection), então os defaults
    // Kotlin não valem e os campos novos viriam null — daí a troca de chave,
    // pra ignorar o cache pré-atualização em vez de arriscar NPE em match().
    private const val KEY_RULES = "rules_json_v2"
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

    /** Casa host+path com as regras em cache. Uma regra com página específica
     * (path não vazio) só se aplica quando o path bater exatamente e tem
     * prioridade sobre uma regra de domínio inteiro do mesmo host — assim
     * uma regra "só essa página" nunca afeta o resto do domínio, e vice-versa. */
    fun match(context: Context, host: String, path: String): CachedRule? {
        val normalizedHost = normalizeHost(host)
        val normalizedPath = normalizePath(path)
        val candidates = getRules(context).filter {
            normalizedHost == it.domain || normalizedHost.endsWith(".${it.domain}")
        }
        candidates.firstOrNull { it.path.isNotBlank() && it.path == normalizedPath }?.let { return it }
        return candidates.firstOrNull { it.path.isBlank() }
    }

    fun normalizeHost(host: String): String = host.trim().lowercase().removePrefix("www.")

    /** Só o caminho (sem esquema/host, query ou fragment), sempre começando
     * com "/" e sem barra final — precisa ficar idêntico à normalização feita
     * no backend (normalizar_path em models.py) para o match funcionar. */
    fun normalizePath(path: String): String {
        var p = path.trim()
        if (p.isEmpty()) return ""
        p = Regex("^https?://[^/]+").replace(p, "")
        if (!p.startsWith("/")) p = "/$p"
        p = p.substringBefore('?').substringBefore('#')
        if (p.length > 1) p = p.trimEnd('/')
        return p
    }

    suspend fun refresh(context: Context): Boolean {
        return try {
            val api = ApiClients.authenticated(context).create(RulesApi::class.java)
            val deviceIdentifier = DevicePrefs(context).deviceIdentifier()
            val remote = api.listRules(deviceIdentifier)
            val rules = remote.filter { it.isActive }.map {
                CachedRule(
                    domain = normalizeHost(it.domain),
                    path = normalizePath(it.path),
                    ruleType = it.ruleType,
                    redirectTo = normalizeHost(it.redirectTo),
                    redirectToPath = normalizePath(it.redirectToPath),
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
