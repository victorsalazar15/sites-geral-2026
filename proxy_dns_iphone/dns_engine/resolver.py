"""Motor de decisao: dado um dominio (e opcionalmente um path e o token de
um dispositivo), decide se a consulta deve ser permitida, bloqueada,
redirecionada ou inspecionada (quando so o proxy consegue decidir, por causa
de regras por URL em HTTPS).

As regras vem do MESMO banco que o backend Django (Controle Parental) usa
pro app Android -- ver db/django_source.py. O "device_token" aqui e o
device_identifier do ChildDevice (ex: "iphone-a1b2c3d4..."), que e o mesmo
valor que vai identificar o aparelho na URL do DoH (Fase 3/4).

Quando o aparelho E identificado (IPv6 dedicado resolvido com sucesso), usa
as regras proprias dele -- que ja incluem as GlobalSiteRule copiadas na
criacao/sincronizadas depois (ver core/views.py no backend). Quando o
aparelho NAO pode ser identificado (rede sem IPv6, cai no IPv4 generico --
device_token None), cai pro fallback: casa direto contra as GlobalSiteRule
(que nao tem dono, valem pra familia toda), em vez de liberar tudo. So
regras BEM especificas de um unico aparelho ficam de fora nesse cenario --
ver _global_index/reload().

Este modulo nao sabe nada sobre DNS ou sockets -- e reutilizado tanto pelo
servidor DNS (dns_engine/server.py) quanto pelos proxies HTTP/TLS (proxy/*.py).
"""
import time
from dataclasses import dataclass

from db import django_source
from dns_engine import device_addressing


@dataclass
class Rule:
    id: int
    domain: str
    path: str | None
    action: str  # block | redirect | monitor
    redirect_target: str | None
    capture_body: bool = False
    replace_response_find: str | None = None
    replace_response_with: str | None = None
    mock_response_enabled: bool = False
    mock_response_status: int = 200
    mock_response_headers: str | None = None
    mock_response_body: str | None = None


@dataclass
class Decision:
    kind: str  # "allow" | "block" | "redirect" | "inspect"
    rule: Rule | None = None

    @property
    def redirect_target(self) -> str | None:
        return self.rule.redirect_target if self.rule else None


def _action_from_rule_type(rule_type: str) -> str:
    """Traduz o rule_type do Django (block/redirect/monitor) pra acao interna.
    "monitor" e uma regra que nao bloqueia nem redireciona -- so existe pra
    poder ligar capture_body num dominio que, de resto, se comporta como se
    nao tivesse regra nenhuma (ver decide_full)."""
    if rule_type == "block":
        return "block"
    if rule_type == "monitor":
        return "monitor"
    return "redirect"


def _combine_redirect_url(redirect_to: str, redirect_to_path: str) -> str | None:
    if not redirect_to:
        return None
    return f"https://{redirect_to}{redirect_to_path or ''}"


def _candidate_suffixes(domain: str) -> list[str]:
    """Do mais especifico para o menos especifico. 'cdn.x.pornhub.com' ->
    ['cdn.x.pornhub.com', 'x.pornhub.com', 'pornhub.com'] (descarta o TLD sozinho)."""
    labels = domain.split(".")
    return [".".join(labels[i:]) for i in range(len(labels) - 1)]


def _path_matches(rule_path: str, request_path: str) -> bool:
    """Casamento por prefixo: regra '/brasileiras' bate com '/brasileiras' e
    '/brasileiras/pagina2', mas nao com '/brasileirasXYZ'."""
    if request_path == rule_path:
        return True
    return request_path.startswith(rule_path.rstrip("/") + "/")


# Dominios que o iOS consulta pra descobrir/ativar o iCloud Private Relay
# (recurso que tunela o trafego do Safari por servidores da Apple com DNS
# proprio, ignorando completamente o perfil de DNS instalado no aparelho).
#
# So bloquear "mask.icloud.com"/"mask-h2.icloud.com" (que e o que a Apple
# documenta oficialmente) deixou passar: os logs do DoH em producao mostram
# que iOS 18+/26+ tambem consulta:
#   - gateway.fe2.apple-dns.net  (ingress gateway Apple-operated da fleet
#     "fe2" dedicada a Private Relay)
#   - apple-native-relay.apple.com  (ativacao do relay nativo, nova feature
#     desde iOS 17)
#   - apac-mask.wrr.me.apple-dns.net, apple-native-relay.mask.apple-dns.net
#     (variantes regionais)
# Sem esses bloqueados, o Private Relay ficava ativo no Safari e nenhum
# site passava pelo nosso proxy -- e o pai tinha que ir em "Ajustes >
# iCloud > Rele Privado" desligar na mao em cada aparelho.
#
# Regra agora bloqueia qualquer label contendo "mask" OU "relay" em
# icloud.com / apple-dns.net / aaplimg.com, mais a fleet "*.fe2.apple-dns.net"
# inteira (reservada a Private Relay), mais "apple-native-relay.*" em
# apple.com. NAO bloqueia gateway.icloud.com (que serve iCloud Drive/Mail/
# etc e tambem apareceria com "gateway") -- apenas gateway.fe2.apple-dns.net.
_PRIVATE_RELAY_PARENT_DOMAINS = (
    "icloud.com",
    "apple-dns.net",
    "aaplimg.com",
)


def _is_private_relay_bootstrap_domain(domain: str) -> bool:
    # Match pela regra generica (mask/relay label) nos parents classicos.
    if domain.endswith(_PRIVATE_RELAY_PARENT_DOMAINS):
        for label in domain.split("."):
            parts = label.split("-")
            if "mask" in parts or "relay" in parts:
                return True
    # Fleet dedicada da Apple pra Private Relay (ingress gateway + servidores
    # de politica). Toda a subzone *.fe2.apple-dns.net e bootstrap do Relay.
    if domain == "fe2.apple-dns.net" or domain.endswith(".fe2.apple-dns.net"):
        return True
    # "apple-native-relay" aparece sob apple.com tambem (nao so icloud.com).
    if "apple-native-relay" in domain:
        return True
    return False


class RuleStore:
    """Cache em memoria das regras ativas, recarregado periodicamente do
    banco do backend Django."""

    def __init__(self):
        # device_token -> domain -> list[Rule]
        self._by_token: dict[str, dict[str, list[Rule]]] = {}
        # domain -> list[Rule], a partir de GlobalSiteRule -- usado so quando
        # device_token e desconhecido (ver _match_level).
        self._global_index: dict[str, list[Rule]] = {}
        # IPv6 (str) -> device_token -- so preenchido quando IPV6_PROXY_PREFIX
        # esta configurado (ver dns_engine/device_addressing.py). E assim que
        # o proxy HTTP/TLS descobre de qual dispositivo veio uma conexao.
        self._token_by_ipv6: dict[str, str] = {}
        self._loaded_at: float = 0.0

    async def reload(self) -> None:
        rows = await django_source.fetch_iphone_rules()
        global_rows = await django_source.fetch_global_rules()
        new_index: dict[str, dict[str, list[Rule]]] = {}
        new_ip_map: dict[str, str] = {}
        for row in rows:
            rule = Rule(
                id=row["id"],
                domain=row["domain"],
                path=row.get("path") or None,
                action=_action_from_rule_type(row["rule_type"]),
                redirect_target=_combine_redirect_url(row.get("redirect_to"), row.get("redirect_to_path")),
                capture_body=bool(row.get("capture_body")),
                replace_response_find=row.get("replace_response_find") or None,
                replace_response_with=row.get("replace_response_with") or None,
                mock_response_enabled=bool(row.get("mock_response_enabled")),
                mock_response_status=row.get("mock_response_status") or 200,
                mock_response_headers=row.get("mock_response_headers") or None,
                mock_response_body=row.get("mock_response_body") or None,
            )
            token = row["device_identifier"]
            token_index = new_index.setdefault(token, {})
            token_index.setdefault(rule.domain, []).append(rule)

            ipv6 = device_addressing.derive_ipv6_for_token(token)
            if ipv6:
                new_ip_map[ipv6] = token
                device_addressing.ensure_address_assigned(ipv6)

        new_global_index: dict[str, list[Rule]] = {}
        for row in global_rows:
            rule = Rule(
                id=row["id"],
                domain=row["domain"],
                path=row.get("path") or None,
                action=_action_from_rule_type(row["rule_type"]),
                redirect_target=_combine_redirect_url(row.get("redirect_to"), row.get("redirect_to_path")),
                capture_body=bool(row.get("capture_body")),
                replace_response_find=row.get("replace_response_find") or None,
                replace_response_with=row.get("replace_response_with") or None,
                mock_response_enabled=bool(row.get("mock_response_enabled")),
                mock_response_status=row.get("mock_response_status") or 200,
                mock_response_headers=row.get("mock_response_headers") or None,
                mock_response_body=row.get("mock_response_body") or None,
            )
            new_global_index.setdefault(rule.domain, []).append(rule)

        self._by_token = new_index
        self._global_index = new_global_index
        self._token_by_ipv6 = new_ip_map
        self._loaded_at = time.time()

    def token_for_ip(self, ip: str) -> str | None:
        """Descobre de qual dispositivo veio uma conexao, a partir do IPv6
        local que ela chegou (nao o IP do cliente -- o IP QUE O PROXY ESTA
        ESCUTANDO nessa conexao especifica, que e unico por dispositivo)."""
        return self._token_by_ipv6.get(ip)

    def known_tokens(self) -> list[str]:
        return list(self._by_token.keys())

    def _match_level(self, domain: str, device_token: str | None) -> tuple[Rule | None, list[Rule]]:
        """Encontra o nivel de dominio mais especifico que tem alguma regra
        pra esse dominio. Retorna (regra_de_dominio_sem_path, [regras_com_path]).

        Regra por aparelho tem prioridade (override especifico), mas cai pra
        regra GERAL sempre que o aparelho (identificado ou nao) nao tem uma
        regra propria pra esse dominio -- ANTES so caia pra geral quando o
        device_token vinha vazio, entao uma regra geral criada depois nunca
        pegava pra nenhum aparelho ja identificado por DoH (ou seja, quase
        todo mundo): o DNS respondia "allow" e nem chegava a mandar pro proxy
        pra inspecao, mesmo com a regra geral ativa e certa no banco."""
        if device_token:
            domain_index = self._by_token.get(device_token)
            if domain_index:
                for suffix in _candidate_suffixes(domain):
                    rules = domain_index.get(suffix)
                    if not rules:
                        continue
                    domain_rule = next((r for r in rules if not r.path), None)
                    path_rules = [r for r in rules if r.path]
                    return domain_rule, path_rules
        for suffix in _candidate_suffixes(domain):
            rules = self._global_index.get(suffix)
            if not rules:
                continue
            domain_rule = next((r for r in rules if not r.path), None)
            path_rules = [r for r in rules if r.path]
            return domain_rule, path_rules
        return None, []

    def decide_dns(self, domain: str, device_token: str | None = None) -> Decision:
        """Decisao possivel de tomar so com o nome do dominio (sem ver o path)."""
        if _is_private_relay_bootstrap_domain(domain):
            return Decision(kind="block")
        domain_rule, path_rules = self._match_level(domain, device_token)
        if path_rules:
            # Existe pelo menos uma regra por URL nesse dominio -> so o proxy,
            # com o path em maos, pode decidir. Manda para inspecao.
            return Decision(kind="inspect", rule=domain_rule)
        if domain_rule is None:
            return Decision(kind="allow")
        if domain_rule.action == "block":
            return Decision(kind="block", rule=domain_rule)
        # redirect ou monitor -> so o proxy consegue decidir/agir com o path em maos.
        return Decision(kind="inspect", rule=domain_rule)

    def decide_full(self, domain: str, path: str, device_token: str | None = None) -> Decision:
        """Decisao com contexto completo (dominio + path), usada pelo proxy
        depois que a conexao ja chegou nele."""
        if _is_private_relay_bootstrap_domain(domain):
            return Decision(kind="block")
        domain_rule, path_rules = self._match_level(domain, device_token)

        best_path_rule = None
        best_len = -1
        for r in path_rules:
            if _path_matches(r.path, path) and len(r.path) > best_len:
                best_path_rule = r
                best_len = len(r.path)

        winning = best_path_rule or domain_rule
        if winning is None:
            return Decision(kind="allow")
        if winning.action == "block":
            return Decision(kind="block", rule=winning)
        if winning.action == "monitor":
            # Nao bloqueia nem redireciona -- passa reto igual um dominio sem
            # regra nenhuma, so que com a regra anexada (winning), pra quem
            # for atender a decisao (proxy/tls_proxy.py) saber se capture_body
            # esta ligado nesse dominio especifico.
            return Decision(kind="allow", rule=winning)
        return Decision(kind="redirect", rule=winning)


# Instancia global compartilhada pelo processo (DNS server e proxies rodam no mesmo processo/VPS).
rule_store = RuleStore()
