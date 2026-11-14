"""Instala e mantem os systemd units do controle parental iPhone
idempotentemente.

Chamado pelo `main.py` no startup. Se tudo ja esta configurado e rodando,
NAO faz nada (evita restart desnecessario). Se algum service esta
faltando, com conteudo diferente, desativado ou parado, aplica so o que
precisa:

  - Escreve o unit file em /etc/systemd/system/ so se o conteudo
    atual nao bate com o esperado
  - `systemctl daemon-reload` so se algum unit foi reescrito
  - `systemctl enable` so se nao esta habilitado
  - `systemctl start` so se nao esta ativo

Precisa rodar como root. Se nao for root, loga aviso e faz nada
(desenvolvimento local em Windows/Mac/Linux nao-root segue funcionando
sem servicos).

Sobrevive a reboot da VPS: como enable cria o symlink em
multi-user.target.wants, o systemd sobe tudo no boot automaticamente
antes do main.py ser chamado de novo.
"""
from __future__ import annotations

import logging
import os
import subprocess
from pathlib import Path

logger = logging.getLogger("bootstrap")

# Caminho onde o proxy fica em producao. Se alguem rodar o main.py de outra
# pasta na VPS, nao vai colidir -- os services referenciam esse WorkingDir.
PROXY_DIR = "/www/proxy_dns_iphone"
VENV_PYTHON = f"{PROXY_DIR}/venv/bin/python"
SYNCED_DJANGO_DB = f"{PROXY_DIR}/data/synced_django.db"

# URL do endpoint publico no backend Django -- pra onde o proxy manda o
# heartbeat de last_seen de cada iPhone (via HTTP POST, sem auth, token no
# path ja e o segredo). E assim que o painel sabe que o iPhone esta "ativo".
BACKEND_HEARTBEAT_URL = "https://controle.confiaro.com/iphone/heartbeat"

# IPv4 publico do PROXY NODE -- vira o rdata do A nas respostas do DoH para
# dominios com regra (block/redirect). Sem isso, o DoH usa 127.0.0.1 como
# fallback (o que quebra tudo: o iPhone tenta conectar nele mesmo e falha).
# Precisa estar no doh-confiaro.service, nao so nos proxy/*.
#
# ATENCAO: na arquitetura de duas VPS este NAO e o IP da maquina que roda o
# DoH (o backend), e sim o da VPS de proxy, que e quem faz o MITM. Ficou fixo
# no IP do backend ate 2026-11-12, enquanto o doh-confiaro.service em producao
# ja apontava para o node 189.31.32.42: qualquer start do main.py reescrevia o
# unit com o valor errado e derrubava o controle parental em silencio.
PROXY_PUBLIC_IP = os.environ.get("PDNS_PROXY_IP", "189.31.32.42")

# IPv6 por dispositivo -- cada iPhone com IPv6 nativo pega um endereco unico
# no /64, e o proxy TLS continua ouvindo direto em [::]:443 pra identificacao
# por device. iPhones em CGNAT (operadora movel brasileira sem IPv6) caem
# no IPv4 e sao roteados pelo nginx stream dispatcher em 0.0.0.0:443
# (nginx-stream/00_sni_dispatch_443.conf) pro proxy TLS em 127.0.0.1:8444 --
# ver nginx-stream/README ou comentarios do dispatcher.
IPV6_PROXY_PREFIX = "2a02:4780:2d:d9c1::/64"
IPV6_PROXY_IFACE = "eth0"

SERVICES: dict[str, str] = {
    "doh-confiaro.service": f"""[Unit]
Description=Controle Parental iPhone - DoH (DNS over HTTPS) backend por token
Documentation=file://{PROXY_DIR}/doh/server.py
After=network.target sync-django-db.service

[Service]
LimitNOFILE=65536
Type=simple
WorkingDirectory={PROXY_DIR}
ExecStart={VENV_PYTHON} -m doh.server
Restart=always
RestartSec=3
Environment=PYTHONUNBUFFERED=1
Environment=PDNS_DJANGO_DB_PATH={SYNCED_DJANGO_DB}
Environment=PDNS_DOH_HOST=127.0.0.1
Environment=PDNS_DOH_PORT=8943
Environment=PDNS_DOH_DOMAIN=controle.confiaro.com
Environment=PDNS_BACKEND_HEARTBEAT_URL={BACKEND_HEARTBEAT_URL}
Environment=PDNS_PROXY_IP={PROXY_PUBLIC_IP}
Environment=PDNS_IPV6_PROXY_PREFIX={IPV6_PROXY_PREFIX}
Environment=PDNS_IPV6_ASSIGN_LOCALLY=true
Environment=PDNS_IPV6_PROXY_IFACE={IPV6_PROXY_IFACE}

[Install]
WantedBy=multi-user.target
""",
    "redirect-http.service": f"""[Unit]
Description=Controle Parental iPhone - Proxy HTTP (redirecionamento porta 80)
After=network.target sync-django-db.service

[Service]
LimitNOFILE=65536
Type=simple
WorkingDirectory={PROXY_DIR}
ExecStart={VENV_PYTHON} -m proxy.http_redirect
Restart=always
RestartSec=3
Environment=PYTHONUNBUFFERED=1
Environment=PDNS_DJANGO_DB_PATH={SYNCED_DJANGO_DB}
Environment=PDNS_HTTP_HOST=skip
Environment=PDNS_HTTP_PORT=80
Environment=PDNS_IPV6_PROXY_PREFIX={IPV6_PROXY_PREFIX}
Environment=PDNS_IPV6_ASSIGN_LOCALLY=true
Environment=PDNS_IPV6_PROXY_IFACE={IPV6_PROXY_IFACE}
Environment=PDNS_BACKEND_HEARTBEAT_URL={BACKEND_HEARTBEAT_URL}

[Install]
WantedBy=multi-user.target
""",
    "redirect-tls.service": f"""[Unit]
Description=Controle Parental iPhone - Proxy TLS seletivo (redirecionamento porta 443)
After=network.target sync-django-db.service

[Service]
LimitNOFILE=65536
Type=simple
WorkingDirectory={PROXY_DIR}
ExecStart={VENV_PYTHON} -m proxy.tls_proxy
Restart=always
RestartSec=3
Environment=PYTHONUNBUFFERED=1
Environment=PDNS_DJANGO_DB_PATH={SYNCED_DJANGO_DB}
Environment=PDNS_TLS_HOST=127.0.0.1
Environment=PDNS_TLS_PORT=8444
Environment=PDNS_TLS_PORT_IPV6=443
Environment=PDNS_IPV6_PROXY_PREFIX={IPV6_PROXY_PREFIX}
Environment=PDNS_IPV6_ASSIGN_LOCALLY=true
Environment=PDNS_IPV6_PROXY_IFACE={IPV6_PROXY_IFACE}
Environment=PDNS_BACKEND_HEARTBEAT_URL={BACKEND_HEARTBEAT_URL}

[Install]
WantedBy=multi-user.target
""",
}

SYSTEMD_DIR = Path("/etc/systemd/system")


def _run(cmd: list[str]) -> tuple[int, str, str]:
    """subprocess.run com captura, nao levanta. Retorna (rc, stdout, stderr)."""
    result = subprocess.run(cmd, capture_output=True, text=True)
    return result.returncode, result.stdout.strip(), result.stderr.strip()


def _is_active(unit: str) -> bool:
    rc, out, _ = _run(["systemctl", "is-active", unit])
    return rc == 0 and out == "active"


def _is_enabled(unit: str) -> bool:
    rc, out, _ = _run(["systemctl", "is-enabled", unit])
    # "enabled" ou "alias" contam como habilitado; "disabled"/"masked"/"static" nao.
    return rc == 0 and out in ("enabled", "enabled-runtime", "alias")


def _read_current(unit: str) -> str | None:
    path = SYSTEMD_DIR / unit
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except Exception as exc:
        logger.warning("nao consegui ler %s: %s", path, exc)
        return None


def _write_unit(unit: str, content: str) -> None:
    path = SYSTEMD_DIR / unit
    path.write_text(content, encoding="utf-8")
    logger.info("gravado %s", path)


def ensure_services() -> dict[str, dict]:
    """Garante que os 3 services estao instalados, habilitados e rodando.

    Retorna um dict por unit com as acoes tomadas, pra ser logado pelo caller.
    Idempotente: se tudo ja esta igual ao esperado, nao reescreve, nao
    recarrega, nao reinicia.
    """
    if os.geteuid() != 0:
        logger.info("bootstrap: nao sou root, pulando (systemd exige root)")
        return {}

    if not SYSTEMD_DIR.is_dir():
        logger.info("bootstrap: %s nao existe (sistema sem systemd?), pulando",
                    SYSTEMD_DIR)
        return {}

    report: dict[str, dict] = {}
    need_daemon_reload = False

    for unit, expected in SERVICES.items():
        actions: list[str] = []
        current = _read_current(unit)
        if current != expected:
            _write_unit(unit, expected)
            actions.append("rewrote" if current else "created")
            need_daemon_reload = True
        report[unit] = {"actions": actions}

    if need_daemon_reload:
        rc, _, err = _run(["systemctl", "daemon-reload"])
        if rc != 0:
            logger.warning("systemctl daemon-reload falhou: %s", err)
        else:
            logger.info("daemon-reload aplicado")

    for unit in SERVICES:
        actions = report[unit]["actions"]
        if not _is_enabled(unit):
            rc, _, err = _run(["systemctl", "enable", unit])
            if rc == 0:
                actions.append("enabled")
            else:
                logger.warning("systemctl enable %s falhou: %s", unit, err)
        if not _is_active(unit):
            rc, _, err = _run(["systemctl", "start", unit])
            if rc == 0:
                actions.append("started")
            else:
                logger.warning("systemctl start %s falhou: %s", unit, err)
        elif "rewrote" in actions:
            # Unit file mudou com systemd rodando a versao antiga. Reinicia
            # pra pegar as novas envs. Se so foi "created", o start logo acima
            # ja colocou no ar com o conteudo novo.
            rc, _, err = _run(["systemctl", "restart", unit])
            if rc == 0:
                actions.append("restarted")
            else:
                logger.warning("systemctl restart %s falhou: %s", unit, err)

    changed = {u: info for u, info in report.items() if info["actions"]}
    if changed:
        for unit, info in changed.items():
            logger.info("bootstrap %s: %s", unit, ", ".join(info["actions"]))
    else:
        logger.info("bootstrap: tudo ja configurado, nada a fazer")

    return report


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    ensure_services()
