r"""
Addon do mitmdump: bloqueia ou redireciona requisicoes de acordo com as
regras cadastradas no MESMO backend Django do app Android de controle
parental (App_de_controle_parental/backend) - modelos SiteRule /
GlobalSiteRule, endpoint GET /api/rules/.

O proxy se autentica como se fosse "mais um aparelho" (o notebook do filho),
usando a mesma conta de e-mail/senha do responsavel. Guarda os tokens JWT em
disco pra nao precisar logar de novo a cada reinicio do servico.

As opcoes (api_base, api_email, api_password, device_identifier, device_name,
token_cache_file, rules_cache_file, refresh_seconds) sao lidas do
config.yaml dentro do confdir do mitmproxy - e o que deploy\Install-ProxyFilter.ps1
gera automaticamente. Passar essas opcoes por --set direto na linha de
comando tambem funciona, mas quebra com valores que tem espaco/parenteses
(ex: device_name) por causa de como o Windows repassa argumentos entre
processos - por isso o instalador usa o config.yaml.
"""
import json
import threading
import time
import urllib.error
import urllib.request

from mitmproxy import http, ctx


def _post_json(url, payload, headers=None):
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("User-Agent", "ParentalControlProxy/1.0")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _get_json(url, headers=None):
    req = urllib.request.Request(url, method="GET")
    req.add_header("User-Agent", "ParentalControlProxy/1.0")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _normalize_domain(value):
    value = (value or "").strip().lower()
    if value.startswith("http://"):
        value = value[7:]
    elif value.startswith("https://"):
        value = value[8:]
    if value.startswith("www."):
        value = value[4:]
    value = value.split("/")[0].split(":")[0]
    return value


def _normalize_path(value):
    value = (value or "").split("?")[0].split("#")[0]
    if not value:
        return ""
    if not value.startswith("/"):
        value = "/" + value
    if len(value) > 1:
        value = value.rstrip("/")
    return value


class AuthClient:
    """Login/refresh de JWT contra o backend Django, com cache em disco."""

    def __init__(self):
        self.access = None
        self.refresh = None

    def _cache_file(self):
        return ctx.options.token_cache_file

    def load_cache(self):
        f = self._cache_file()
        if not f:
            return
        try:
            # utf-8-sig: o PowerShell grava esses arquivos como UTF-8 com BOM,
            # e "utf-8" puro nao remove o BOM sozinho (json.load quebraria).
            with open(f, "r", encoding="utf-8-sig") as fh:
                data = json.load(fh)
            self.access = data.get("access")
            self.refresh = data.get("refresh")
        except Exception:
            pass

    def save_cache(self):
        f = self._cache_file()
        if not f:
            return
        try:
            with open(f, "w", encoding="utf-8") as fh:
                json.dump({"access": self.access, "refresh": self.refresh}, fh)
        except Exception as e:
            ctx.log.warn(f"nao consegui gravar cache de tokens: {e}")

    def login(self):
        if not ctx.options.api_email or not ctx.options.api_password:
            raise RuntimeError(
                "sem token em cache e sem api_email/api_password configurados - "
                "rode o instalador de novo pra logar"
            )
        base = ctx.options.api_base.rstrip("/")
        data = _post_json(
            f"{base}/api/auth/login/",
            {
                "email": ctx.options.api_email,
                "password": ctx.options.api_password,
                "device_identifier": ctx.options.device_identifier,
                "device_name": ctx.options.device_name or "Notebook (Windows)",
                "app_version": "proxy-1.0",
            },
        )
        self.access = data.get("access")
        self.refresh = data.get("refresh")
        self.save_cache()
        ctx.log.info("login no backend feito com sucesso")

    def do_refresh(self):
        if not self.refresh:
            raise RuntimeError("sem refresh token em cache")
        base = ctx.options.api_base.rstrip("/")
        data = _post_json(f"{base}/api/auth/refresh/", {"refresh": self.refresh})
        self.access = data.get("access")
        if data.get("refresh"):
            self.refresh = data["refresh"]
        self.save_cache()

    def ensure_authenticated(self):
        if not self.access:
            self.load_cache()
        if self.access:
            return
        if self.refresh:
            try:
                self.do_refresh()
                return
            except Exception as e:
                ctx.log.warn(f"refresh falhou ({e}), vou logar de novo")
        self.login()

    def auth_header(self):
        return {"Authorization": f"Bearer {self.access}"} if self.access else {}


class RulesFilter:
    def __init__(self):
        self.rules = []
        self._lock = threading.Lock()
        self.auth = AuthClient()

    def load(self):
        cache_file = ctx.options.rules_cache_file
        refresh_seconds = ctx.options.refresh_seconds or 60

        # ponto de partida: ultima lista conhecida em disco, sobrevive a reinicio do servico
        if cache_file:
            try:
                with open(cache_file, "r", encoding="utf-8-sig") as f:
                    self._set_rules(json.load(f), "cache em disco")
            except Exception:
                pass

        threading.Thread(target=self._refresh_loop, args=(refresh_seconds,), daemon=True).start()

    def _fetch_rules(self):
        base = ctx.options.api_base.rstrip("/")
        device_identifier = ctx.options.device_identifier
        url = f"{base}/api/rules/?device_identifier={device_identifier}"

        self.auth.ensure_authenticated()
        try:
            return _get_json(url, self.auth.auth_header())
        except urllib.error.HTTPError as e:
            if e.code == 401:
                # token expirou/invalido - relogar uma vez e tentar de novo
                self.auth.access = None
                self.auth.ensure_authenticated()
                return _get_json(url, self.auth.auth_header())
            raise

    def _refresh_loop(self, refresh_seconds):
        while True:
            try:
                rules = self._fetch_rules()
                self._set_rules(rules, "backend")
                cache_file = ctx.options.rules_cache_file
                if cache_file:
                    try:
                        with open(cache_file, "w", encoding="utf-8") as f:
                            json.dump(rules, f)
                    except Exception as e:
                        ctx.log.warn(f"nao consegui gravar cache de regras: {e}")
            except Exception as e:
                ctx.log.warn(
                    f"nao consegui atualizar regras do backend ({e}) - mantendo ultima lista conhecida"
                )
            time.sleep(refresh_seconds)

    def _set_rules(self, rules, source):
        with self._lock:
            self.rules = rules
        ctx.log.info(f"{len(rules)} regra(s) carregada(s) de {source}")

    def match(self, host, path):
        host = _normalize_domain(host)
        req_path = _normalize_path(path)

        with self._lock:
            rules = list(self.rules)

        for rule in rules:
            if not rule.get("is_active", True):
                continue
            rule_domain = _normalize_domain(rule.get("domain"))
            if not rule_domain:
                continue
            if not (host == rule_domain or host.endswith("." + rule_domain)):
                continue

            rule_path = _normalize_path(rule.get("path"))
            if rule_path and rule_path != req_path:
                continue  # regra de pagina especifica, mas o path nao bate

            return rule
        return None

    def is_redirect_target(self, host):
        host = _normalize_domain(host)

        with self._lock:
            rules = list(self.rules)

        for rule in rules:
            if not rule.get("is_active", True):
                continue
            if rule.get("rule_type") != "redirect":
                continue
            target_domain = _normalize_domain(rule.get("redirect_to") or "www.google.com")
            if not target_domain:
                continue
            if host == target_domain or host.endswith("." + target_domain):
                return True
        return False


rules_filter = RulesFilter()


def load(loader):
    loader.add_option("api_base", str, "", "URL base do backend (ex: https://sua-vps.com)")
    loader.add_option("api_email", str, "", "E-mail da conta do responsavel no backend")
    loader.add_option("api_password", str, "", "Senha da conta do responsavel no backend")
    loader.add_option(
        "device_identifier", str, "notebook-windows", "Identificador deste PC no backend"
    )
    loader.add_option("device_name", str, "Notebook (Windows)", "Nome exibido pro aparelho")
    loader.add_option(
        "token_cache_file", str, "", "Arquivo local pra cachear os tokens JWT"
    )
    loader.add_option(
        "rules_cache_file", str, "", "Arquivo local pra cachear a ultima lista de regras"
    )
    loader.add_option(
        "refresh_seconds", int, 60, "Intervalo em segundos entre atualizacoes da lista"
    )


def running():
    rules_filter.load()


def _iframe_swap_page(target):
    # pagina em branco com um iframe ocupando a tela inteira - a aba nunca
    # navega de verdade, entao a URL na barra continua sendo a original.
    # SEM allow-top-navigation(-by-user-activation): mesmo que a pagina
    # carregada tente forcar navegacao da aba (ex: clique em algo dentro do
    # Google), o sandbox bloqueia e a URL na barra nunca muda.
    html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<style>html,body,iframe{{margin:0;padding:0;width:100%;height:100%;border:none;overflow:hidden;display:block}}</style>
</head><body>
<iframe src="{target}"
    sandbox="allow-scripts allow-same-origin allow-forms allow-popups"
    referrerpolicy="no-referrer"></iframe>
</body></html>"""
    return html.encode("utf-8")


def request(flow: http.HTTPFlow) -> None:
    host = flow.request.pretty_host
    path = flow.request.path
    rule = rules_filter.match(host, path)
    if not rule:
        return

    rule_type = rule.get("rule_type")
    if rule_type == "redirect":
        target_domain = rule.get("redirect_to") or "www.google.com"
        target_path = rule.get("redirect_to_path") or ""
        target = f"https://{target_domain}{target_path}"
        flow.response = http.Response.make(
            200, _iframe_swap_page(target), {"Content-Type": "text/html; charset=utf-8"}
        )
        ctx.log.info(f"[redirect-iframe] {host}{path} -> {target}")
    elif rule_type == "block":
        flow.response = http.Response.make(
            403,
            b"<html><body><h1>Site bloqueado</h1></body></html>",
            {"Content-Type": "text/html"},
        )
        ctx.log.info(f"[block] {host}{path}")


def response(flow: http.HTTPFlow) -> None:
    # so mexe na resposta de dominios que sao destino de alguma regra de
    # redirect (o "google.com" etc.) - deixa tudo mais passar intacto.
    if not flow.response:
        return
    host = flow.request.pretty_host
    if not rules_filter.is_redirect_target(host):
        return

    headers = flow.response.headers
    if "X-Frame-Options" in headers:
        del headers["X-Frame-Options"]
    if "Content-Security-Policy" in headers:
        del headers["Content-Security-Policy"]
    if "Content-Security-Policy-Report-Only" in headers:
        del headers["Content-Security-Policy-Report-Only"]
