"""Setup idempotente de UMA VPS inteira como "proxy node" do controle parental.

Um unico arquivo transforma uma VPS Ubuntu/Debian limpa em tudo que a VPS3
atual faz:

  - nginx reverse proxy porta 80 -> backend Django (VPS backend)
  - nginx stream dispatcher porta 443:
      * SNI de dominios hospedados na VPS backend -> passthrough TCP:443
        (preserva cert Let's Encrypt original da VPS backend, sem terminar
        TLS aqui)
      * SNI *.probe.<dominio publico> -> Python redirect-tls local
        (cert mitmproxy)
      * SNI de sites locais hospedados aqui (ex: estacio...) -> nginx HTTP
        backend local em 127.0.0.1:8443
      * Qualquer outro SNI (sites bloqueados/inspecionados) -> Python
        redirect-tls local em 127.0.0.1:8444 (gera cert MITM dinamico)
  - Python redirect-tls em 127.0.0.1:8444 (IPv4) + [::]:443 (IPv6) com
    MITM seletivo guiado pelo banco Django (sync periodico via scp)

USO:

    # Da MAQUINA DE ADMIN (nao da VPS):
    #   1) Garante uma SSH key que permita acesso as 2 VPS:
    #      ssh-keygen -t ed25519 -f ~/.ssh/proxynode -C proxynode
    #      ssh-copy-id -i ~/.ssh/proxynode.pub root@<VPS-backend>
    #      ssh-copy-id -i ~/.ssh/proxynode.pub root@<VPS-proxy-node>
    #   2) Copia este arquivo + o resto do /www/proxy_dns_iphone pra VPS-proxy-node
    #      (rsync, scp ou git clone):
    #      rsync -az /www/proxy_dns_iphone/ root@<VPS-proxy-node>:/www/proxy_dns_iphone/
    #   3) Executa este setup na VPS-proxy-node:
    #      ssh root@<VPS-proxy-node> "cd /www/proxy_dns_iphone && \
    #         python3 scripts/setup_proxy_node.py --backend-host <IP-VPS-backend>"
    #   4) Da VPS-backend, muda o PDNS_PROXY_IP do doh-confiaro.service pra
    #      apontar pra <IP-VPS-proxy-node> e restart doh-confiaro.

E IDEMPOTENTE: rodar de novo so aplica o que mudou. Sobrevive a reboot (tudo
em systemd + enable).

MOTIVO desta arquitetura (resumindo pra sessoes futuras):
    * Em dez/2026 a infra tinha backend Django + proxy TLS na MESMA VPS2,
      mas VPS2 roda aaPanel com ~40 sites hospedados em nginx 443. O Python
      redirect-tls nao conseguia bindar 443 e ia pra "host=skip", so IPv6.
      iPhones em CGNAT brasileiro (Vivo/Claro/TIM sem IPv6 nativo) caiam no
      IPv4 do nginx, pegavam o primeiro cert alfabetico (que nao bate com
      o SNI) e o Safari/Chrome recusavam a conexao -- bloqueio/redirect
      nunca chegava a aparecer.
    * Solucao: separar. VPS "backend" fica com Django+DoH+sites normais;
      VPS "proxy node" tem nginx dedicado (stream dispatcher 443 ++ reverse
      proxy 80) + Python redirect-tls sozinho em 443. DoH responde A=proxy
      node pra dominios inspect/redirect/probe -- iPhone conecta no proxy
      node direto, Python gera cert MITM dinamico pelo SNI pedido, aplica
      regra, serve redirect/block.

NAO ROTACIONA CHAVES DA CA. Puxa a CA existente da VPS-backend (da pasta
ca/generated/). Se nao existir ainda, o backend precisa gerar primeiro.
"""
from __future__ import annotations

import argparse
import logging
import os
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

logger = logging.getLogger("setup_proxy_node")

PROXY_DIR = "/www/proxy_dns_iphone"
VENV_PYTHON = f"{PROXY_DIR}/venv/bin/python"
DATA_DIR = f"{PROXY_DIR}/data"
CA_DIR = f"{PROXY_DIR}/ca/generated"
SYNCED_DJANGO_DB = f"{DATA_DIR}/synced_django.db"

# Pacotes apt que o node precisa. nginx-full garante stream + ssl_preread modules.
APT_PACKAGES = [
    "python3-venv",
    "python3-pip",
    "nginx-full",
    "openssh-client",
    "rsync",
]

# Arquivo de nginx.conf principal. Default do Debian/Ubuntu.
NGINX_MAIN_CONF = "/etc/nginx/nginx.conf"
NGINX_STREAM_DIR = "/etc/nginx/stream.d"
NGINX_REVERSE_PROXY_80 = "/etc/nginx/sites-enabled/proxy"
NGINX_STREAM_DISPATCH = "/etc/nginx/stream.d/sni_dispatch.conf"

SYSTEMD_DIR = Path("/etc/systemd/system")

# Dominios hospedados na VPS-backend (passthrough TCP:443 pra la, sem
# terminar TLS aqui -- preserva o cert Lets Encrypt original). Inclui todas
# as apex zones que a VPS backend serve. Pode ser estendido no futuro sem
# refletir em outras partes do codigo.
DEFAULT_BACKEND_DOMAINS = [
    "confiaro.com",
    "diretordiploma.com",
    "diploflex.com",
    "diplofacil.com",
    "consultadiploma.digital",
    "consultaregistro.com",
    "suaformacaoaqui.com",
    "conselho.site",
    "gobvo.com",
    "raphaelsouzaadvocacia.adv.br",
    "comprardiploma.net",
]

# Dominios hospedados LOCALMENTE neste node (nginx HTTP serve direto aqui,
# sem passthrough). Exemplo: estacio.br.consultadiploma.digital que ficou
# na VPS3 depois da reestruturacao. Vazio por padrao -- o admin edita
# essa lista ou passa --local-sites se quiser hospedar algo local no node.
DEFAULT_LOCAL_SITES: list[str] = []

# Timeout de conexao proxy_pass no stream.
STREAM_PROXY_TIMEOUT = "300s"
STREAM_CONNECT_TIMEOUT = "5s"


def _run(cmd: list[str], check: bool = True, capture: bool = True) -> subprocess.CompletedProcess:
    logger.debug("run: %s", " ".join(cmd))
    kw = {"text": True}
    if capture:
        kw["capture_output"] = True
    return subprocess.run(cmd, check=check, **kw)


def _need_root() -> None:
    if os.geteuid() != 0:
        logger.error("Este script precisa rodar como root (use sudo).")
        sys.exit(1)


def install_packages() -> None:
    logger.info("Instalando pacotes apt: %s", " ".join(APT_PACKAGES))
    env = os.environ.copy()
    env["DEBIAN_FRONTEND"] = "noninteractive"
    subprocess.run(["apt-get", "update", "-qq"], check=True, env=env)
    subprocess.run(
        ["apt-get", "install", "-y", "-qq", *APT_PACKAGES],
        check=True, env=env,
    )
    # Garante nginx habilitado e rodando (survive reboot). apt-get ja faz isso
    # na maioria dos Debian/Ubuntu, mas idempotente: so garante.
    subprocess.run(["systemctl", "enable", "--now", "nginx"], check=False)
    # Se tem ufw ativo, libera 80/443 (comum em VPS novas)
    ufw_check = subprocess.run(["ufw", "status"], capture_output=True, text=True)
    if ufw_check.returncode == 0 and "Status: active" in ufw_check.stdout:
        logger.info("ufw ativo detectado -- liberando 80/443")
        subprocess.run(["ufw", "allow", "80/tcp"], check=False)
        subprocess.run(["ufw", "allow", "443/tcp"], check=False)


def ensure_dirs() -> None:
    for d in (DATA_DIR, CA_DIR, NGINX_STREAM_DIR, "/var/log/nginx"):
        Path(d).mkdir(parents=True, exist_ok=True)


def ensure_venv() -> None:
    venv_path = Path(PROXY_DIR) / "venv"
    if not (venv_path / "bin" / "python").exists():
        logger.info("Criando venv em %s", venv_path)
        _run(["python3", "-m", "venv", str(venv_path)], capture=False)
    req = Path(PROXY_DIR) / "requirements.txt"
    if not req.exists():
        raise RuntimeError(f"requirements.txt nao existe em {req}")
    logger.info("pip install -r requirements.txt")
    _run([str(venv_path / "bin" / "pip"), "install", "-q", "-r", str(req)], capture=False)


def pull_from_backend(backend_host: str, ssh_key: str, ssh_user: str) -> None:
    """Puxa CA mitmproxy + snapshot do banco Django da VPS-backend.

    Idempotente: se os arquivos ja existem com conteudo, nao sobrescreve
    (o sync periodico do banco Django cuida dos updates futuros).
    """
    ssh_opts = ["-i", ssh_key, "-o", "StrictHostKeyChecking=accept-new", "-o", "BatchMode=yes"]
    scp_base = ["scp", *ssh_opts]
    remote = f"{ssh_user}@{backend_host}"

    # CA mitmproxy (so puxa se nao tem localmente -- essa CA nao rotaciona)
    ca_files = ["root_ca.crt", "root_ca.key", "root_ca.der", "probe_wildcard.crt", "probe_wildcard.key"]
    for f in ca_files:
        local = Path(CA_DIR) / f
        if local.exists() and local.stat().st_size > 0:
            logger.info("CA %s ja existe localmente, pulando", f)
            continue
        logger.info("Puxando %s da VPS backend", f)
        _run(scp_base + [f"{remote}:{PROXY_DIR}/ca/generated/{f}", str(local)], capture=False)
    # Permissoes do CA
    for k in ("root_ca.key", "probe_wildcard.key"):
        p = Path(CA_DIR) / k
        if p.exists():
            p.chmod(0o640)
            try:
                shutil.chown(p, user="root", group="www-data")
            except (LookupError, PermissionError):
                pass

    # Snapshot inicial do banco Django (o sync-django-db-from-backend.service
    # cuida dos refreshes continuos depois)
    logger.info("Puxando snapshot inicial do banco Django")
    _run(scp_base + [f"{remote}:{PROXY_DIR}/data/synced_django.db", SYNCED_DJANGO_DB], check=False, capture=False)


def ensure_nginx_main_has_stream() -> bool:
    """Garante que /etc/nginx/nginx.conf tem um bloco stream {} incluindo
    /etc/nginx/stream.d/*.conf. Retorna True se precisou modificar."""
    conf = Path(NGINX_MAIN_CONF).read_text()
    if "include /etc/nginx/stream.d/" in conf:
        return False
    logger.info("Adicionando bloco stream {} ao %s", NGINX_MAIN_CONF)
    with open(NGINX_MAIN_CONF, "a") as f:
        f.write(textwrap.dedent("""

            stream {
                log_format basic '$remote_addr $ssl_preread_server_name -> $upstream_addr $status $bytes_sent $bytes_received $session_time';
                include /etc/nginx/stream.d/*.conf;
            }
            """))
    return True


def write_nginx_reverse_proxy_80(backend_host: str) -> None:
    """Cria o server block default porta 80 que faz reverse proxy HTTP pra
    o backend Django. E quem Cloudflare bate quando o painel e requisitado."""
    content = textwrap.dedent(f"""\
        # Anti-flood simples pra 80
        limit_req_zone $binary_remote_addr zone=global:10m rate=10r/s;

        # Suporte a WebSocket (preservar Upgrade/Connection pro backend)
        map $http_upgrade $connection_upgrade {{
            default upgrade;
            ''      '';
        }}

        server {{
            listen 80 default_server;
            listen [::]:80 default_server;
            server_name _;

            real_ip_header CF-Connecting-IP;
            server_tokens off;

            location / {{
                limit_req zone=global burst=20 nodelay;

                proxy_pass http://{backend_host};

                proxy_http_version 1.1;
                proxy_set_header Upgrade $http_upgrade;
                proxy_set_header Connection $connection_upgrade;
                proxy_set_header Host $host;
                proxy_set_header X-Real-IP $remote_addr;
                proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
                proxy_set_header X-Forwarded-Proto $scheme;

                proxy_read_timeout 86400s;
                proxy_send_timeout 86400s;
                proxy_connect_timeout 60s;
            }}
        }}
        """)
    _atomic_write(NGINX_REVERSE_PROXY_80, content)


def write_nginx_stream_dispatch(
    backend_host: str,
    backend_domains: list[str],
    local_sites: list[str],
) -> None:
    """Gera o SNI dispatcher da porta 443. Ordem IMPORTA:
      1. probe.*.<zone> -> Python local (cert MITM)
      2. sites locais hospedados aqui -> nginx HTTP local
      3. zones da VPS backend -> passthrough TCP:443
      4. default -> Python local
    """
    map_lines: list[str] = []
    # Probe (mais especifico) primeiro -- qualquer *.probe.<zone> em
    # qualquer dominio (ex: xyz.probe.controle.confiaro.com) vai pro
    # Python local que gera cert MITM assinado pela CA mitmproxy.
    map_lines.append(r'    ~^(.+\.)?probe\.[a-z0-9.-]+$        127.0.0.1:8444;')
    # Sites locais hospedados aqui (nginx HTTP backend em 127.0.0.1:8443)
    for site in local_sites:
        esc = site.replace(".", r"\.")
        map_lines.append(f"    ~^(.+\\.)?{esc}$        127.0.0.1:8443;")
    # Zones da VPS backend -> passthrough TCP:443 (preserva cert Lets Encrypt
    # original da VPS backend)
    for zone in backend_domains:
        esc = zone.replace(".", r"\.")
        map_lines.append(f"    ~^(.+\\.)?{esc}$        {backend_host}:443;")
    # Default: qualquer SNI nao conhecido -> Python local, que gera cert
    # MITM dinamico pelo SNI pedido e aplica regra do banco Django.
    map_lines.append("    default        127.0.0.1:8444;")

    content = (
        "# Gerado por scripts/setup_proxy_node.py -- edite la, nao aqui.\n"
        "map $ssl_preread_server_name $sni_target {\n"
        + "\n".join(map_lines)
        + "\n}\n"
        "\n"
        "server {\n"
        "    listen 0.0.0.0:443;\n"
        "    ssl_preread on;\n"
        "    proxy_pass $sni_target;\n"
        f"    proxy_connect_timeout {STREAM_CONNECT_TIMEOUT};\n"
        f"    proxy_timeout {STREAM_PROXY_TIMEOUT};\n"
        "    error_log /var/log/nginx/stream-sni-dispatch.error.log;\n"
        "    access_log /var/log/nginx/stream-sni-dispatch.access.log basic;\n"
        "}\n"
    )
    _atomic_write(NGINX_STREAM_DISPATCH, content)


def write_systemd_units(backend_host: str, heartbeat_url: str, sync_interval: int) -> set[str]:
    """Gera os systemd units. Retorna o set de units que foram reescritos
    (pra o caller decidir se precisa reload+restart)."""
    changed: set[str] = set()

    # Sync periodico do banco Django da VPS backend pra ca
    sync_svc_name = "sync-django-db-from-backend.service"
    sync_timer_name = "sync-django-db-from-backend.timer"

    sync_svc = textwrap.dedent(f"""\
        [Unit]
        Description=Sync periodico do banco Django da VPS backend
        After=network.target

        [Service]
        Type=oneshot
        ExecStart=/usr/bin/scp -i /root/.ssh/pull_from_backend -o StrictHostKeyChecking=accept-new -o BatchMode=yes root@{backend_host}:{PROXY_DIR}/data/synced_django.db {SYNCED_DJANGO_DB}.tmp
        ExecStartPost=/bin/mv {SYNCED_DJANGO_DB}.tmp {SYNCED_DJANGO_DB}
        """)

    sync_timer = textwrap.dedent(f"""\
        [Unit]
        Description=Trigger sync banco Django a cada {sync_interval}s

        [Timer]
        OnBootSec=30s
        OnUnitActiveSec={sync_interval}s
        AccuracySec=1s

        [Install]
        WantedBy=timers.target
        """)

    # Python redirect-tls (o nucleo do MITM seletivo)
    tls_svc = textwrap.dedent(f"""\
        [Unit]
        Description=Controle Parental iPhone - Proxy TLS seletivo (node)
        After=network.target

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
        Environment=PDNS_CA_DIR={CA_DIR}
        Environment=PDNS_BACKEND_HEARTBEAT_URL={heartbeat_url}

        [Install]
        WantedBy=multi-user.target
        """)

    for name, content in (
        (sync_svc_name, sync_svc),
        (sync_timer_name, sync_timer),
        ("redirect-tls.service", tls_svc),
    ):
        path = SYSTEMD_DIR / name
        current = path.read_text() if path.exists() else None
        if current != content:
            path.write_text(content)
            changed.add(name)

    return changed


def _atomic_write(path: str, content: str) -> None:
    """Escreve so se o conteudo mudou (evita churn de reload). Permissao 644."""
    p = Path(path)
    if p.exists() and p.read_text() == content:
        return
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(content)
    tmp.chmod(0o644)
    tmp.replace(p)
    logger.info("gravado %s", path)


def enable_and_start_services(reload_systemd: bool, start_units: list[str]) -> None:
    if reload_systemd:
        _run(["systemctl", "daemon-reload"], capture=False)
    for u in start_units:
        _run(["systemctl", "enable", u], check=False, capture=False)
    for u in start_units:
        _run(["systemctl", "restart", u], check=False, capture=False)


def nginx_test_and_reload() -> None:
    logger.info("nginx -t")
    _run(["nginx", "-t"], capture=False)
    logger.info("nginx -s reload")
    _run(["nginx", "-s", "reload"], capture=False)


def self_test(backend_host: str) -> None:
    import urllib.request

    logger.info("--- teste sanidade ---")
    ok = True

    # Teste 1: SNI passthrough pra backend (deve retornar cert da VPS backend,
    # NAO cert MITM)
    try:
        r = subprocess.run(
            ["openssl", "s_client", "-connect", "127.0.0.1:443",
             "-servername", f"controle.{backend_domain_sample()}"],
            input=b"", capture_output=True, timeout=5,
        )
        if b"Security Root CA" in r.stdout:
            logger.error("FALHA: SNI de dominio backend caiu no cert MITM -- dispatcher map errado")
            ok = False
        else:
            logger.info("OK: SNI backend passthrough")
    except Exception as e:
        logger.warning("openssl teste 1 falhou: %s", e)

    # Teste 2: SNI unknown -> cert MITM
    try:
        r = subprocess.run(
            ["openssl", "s_client", "-connect", "127.0.0.1:443",
             "-servername", "qualquer-site-random.example"],
            input=b"", capture_output=True, timeout=5,
        )
        if b"Security Root CA" in r.stdout:
            logger.info("OK: SNI unknown gera cert MITM")
        else:
            logger.error("FALHA: SNI unknown NAO gerou cert MITM")
            ok = False
    except Exception as e:
        logger.warning("openssl teste 2 falhou: %s", e)

    if not ok:
        sys.exit(2)


def backend_domain_sample() -> str:
    return DEFAULT_BACKEND_DOMAINS[0]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Setup VPS como proxy node do controle parental iPhone.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--backend-host", required=True,
                        help="IP/hostname da VPS backend (ex: 31.97.143.46)")
    parser.add_argument("--backend-ssh-key", default="/root/.ssh/pull_from_backend",
                        help="Caminho da chave SSH pra puxar CA + banco da VPS backend")
    parser.add_argument("--backend-ssh-user", default="root")
    parser.add_argument("--heartbeat-url", default="https://controle.confiaro.com/iphone/heartbeat")
    parser.add_argument("--sync-interval", type=int, default=30,
                        help="Segundos entre syncs do banco Django")
    parser.add_argument("--local-site", action="append", default=[],
                        help="Dominio hospedado localmente neste node (pode repetir). "
                             "Default nenhum -- o dispatcher manda tudo pra backend ou Python.")
    parser.add_argument("--skip-packages", action="store_true",
                        help="Pular apt install (util em re-runs)")
    parser.add_argument("--skip-pull", action="store_true",
                        help="Pular scp da CA/banco (util se ja tem copia local)")
    parser.add_argument("--debug", action="store_true")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.debug else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    _need_root()

    local_sites = args.local_site or DEFAULT_LOCAL_SITES

    if not args.skip_packages:
        install_packages()
    ensure_dirs()
    ensure_venv()
    if not args.skip_pull:
        if not Path(args.backend_ssh_key).exists():
            logger.error(
                "Chave SSH %s nao existe. Gere com `ssh-keygen -t ed25519 "
                "-f %s` e autorize em root@%s (~/.ssh/authorized_keys). "
                "Ou passe --skip-pull se a CA ja esta em %s.",
                args.backend_ssh_key, args.backend_ssh_key,
                args.backend_host, CA_DIR,
            )
            sys.exit(1)
        pull_from_backend(args.backend_host, args.backend_ssh_key, args.backend_ssh_user)

    # Nginx
    nginx_changed = ensure_nginx_main_has_stream()
    write_nginx_reverse_proxy_80(args.backend_host)
    write_nginx_stream_dispatch(args.backend_host, DEFAULT_BACKEND_DOMAINS, local_sites)
    nginx_test_and_reload()

    # Systemd
    changed_units = write_systemd_units(args.backend_host, args.heartbeat_url, args.sync_interval)
    if changed_units or nginx_changed:
        _run(["systemctl", "daemon-reload"], capture=False)
    enable_and_start_services(
        reload_systemd=bool(changed_units),
        start_units=[
            "redirect-tls.service",
            "sync-django-db-from-backend.timer",
        ],
    )

    # Self-test
    self_test(args.backend_host)

    logger.info("")
    logger.info("Setup concluido. Proximo passo MANUAL na VPS backend:")
    logger.info("  Editar /etc/systemd/system/doh-confiaro.service e trocar")
    logger.info("  Environment=PDNS_PROXY_IP=... pra o IP DESTE node, depois:")
    logger.info("  systemctl daemon-reload && systemctl restart doh-confiaro")


if __name__ == "__main__":
    main()
