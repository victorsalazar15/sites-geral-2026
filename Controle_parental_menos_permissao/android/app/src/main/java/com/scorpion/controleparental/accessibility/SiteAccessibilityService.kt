package com.scorpion.controleparental.accessibility

import android.accessibilityservice.AccessibilityService
import android.content.Intent
import android.net.Uri
import android.util.Log
import android.view.accessibility.AccessibilityEvent
import com.scorpion.controleparental.auth.DevicePrefs
import com.scorpion.controleparental.rules.RulesRepository

/**
 * Observa a barra de endereço dos navegadores suportados. Quando detecta um
 * domínio (ou uma página específica dele) com regra ativa, age antes da
 * página carregar de fato:
 * - "redirect": abre o destino configurado (domínio ou página específica).
 * - "block": manda o navegador para a página de aviso servida pelo painel.
 * Regra com página específica só age nessa página exata; o resto do domínio
 * segue livre (ver RulesRepository.match).
 *
 * Esse é o mecanismo que realmente impede/redireciona a navegação neste app.
 * Uma tentativa de bloqueio a nível de DNS via VPN local foi testada em
 * aparelho real e descartada: o navegador segue usando os servidores DNS
 * reais da rede em vez do da VPN, e a VPN ainda quebrava o tráfego IPv6 do
 * aparelho sem trazer benefício nenhum. Por isso o Accessibility Service é o
 * único mecanismo hoje, não um reforço.
 *
 * Nota: URIs `data:` não funcionam aqui — o Chrome recusa abrir esse esquema
 * quando chega via Intent de outro app (bloqueio de segurança do próprio
 * Chrome), por isso a página de bloqueio é servida pelo backend Django.
 */
class SiteAccessibilityService : AccessibilityService() {

    private val lastActionAt = HashMap<String, Long>()

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        val packageName = event?.packageName?.toString() ?: return
        val urlBarId = URL_BAR_IDS[packageName] ?: return

        val root = rootInActiveWindow ?: return
        val nodes = root.findAccessibilityNodeInfosByViewId(urlBarId)
        val addressText = nodes.firstOrNull()?.text?.toString()
        if (addressText.isNullOrBlank()) return

        val uri = parseAddress(addressText) ?: return
        val host = uri.host?.lowercase() ?: return
        val path = uri.path ?: "/"
        val rule = RulesRepository.match(applicationContext, host, path) ?: return

        val destinationUrl = if (rule.ruleType == "redirect" && rule.redirectTo.isNotBlank()) {
            "https://${rule.redirectTo}${rule.redirectToPath}"
        } else {
            blockedPageUrl(host, path)
        }

        navigateAwayFrom(host, path, destinationUrl)
    }

    private fun parseAddress(text: String): Uri? {
        val withScheme = if (text.contains("://")) text else "http://$text"
        return try {
            Uri.parse(withScheme)
        } catch (e: Exception) {
            null
        }
    }

    private fun blockedPageUrl(host: String, path: String): String {
        val base = DevicePrefs(applicationContext).serverUrl().trimEnd('/')
        val normalizedPath = RulesRepository.normalizePath(path)
        val pathParam = if (normalizedPath.isNotBlank()) "&path=${Uri.encode(normalizedPath)}" else ""
        return "$base/blocked/?domain=${Uri.encode(host)}$pathParam"
    }

    private fun navigateAwayFrom(originalHost: String, originalPath: String, destinationUrl: String?) {
        if (destinationUrl == null) return

        val key = "$originalHost$originalPath"
        val now = System.currentTimeMillis()
        val last = lastActionAt[key] ?: 0L
        if (now - last < ACTION_COOLDOWN_MS) return
        lastActionAt[key] = now

        try {
            val intent = Intent(Intent.ACTION_VIEW, Uri.parse(destinationUrl)).apply {
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            }
            startActivity(intent)
        } catch (e: Exception) {
            Log.w(TAG, "Falha ao navegar para longe de $originalHost$originalPath: ${e.message}")
        }
    }

    override fun onInterrupt() {}

    companion object {
        private const val TAG = "SiteAccessibilityService"
        private const val ACTION_COOLDOWN_MS = 4000L

        private val URL_BAR_IDS = mapOf(
            "com.android.chrome" to "com.android.chrome:id/url_bar",
            "com.sec.android.app.sbrowser" to "com.sec.android.app.sbrowser:id/location_bar_edit_text",
            "org.mozilla.firefox" to "org.mozilla.firefox:id/mozac_browser_toolbar_url_view",
            "com.microsoft.emmx" to "com.microsoft.emmx:id/url_bar",
            "com.brave.browser" to "com.brave.browser:id/url_bar",
            "com.opera.browser" to "com.opera.browser:id/url_field",
        )
    }
}
