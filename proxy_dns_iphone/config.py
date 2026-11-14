"""Configuracao central do sistema. Sobrescrevivel via variaveis de ambiente."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

# --- Banco de dados local (so guarda o log de consultas -- os dispositivos e
# regras de redirecionamento agora vem do backend Django, ver DJANGO_DB_PATH) ---
DB_PATH = os.environ.get("PDNS_DB_PATH", str(BASE_DIR / "data" / "parental.db"))

# --- Banco do backend Django (Controle Parental) -- MESMO dado que o app
# Android usa. E daqui que o motor de decisao le ChildDevice/SiteRule.
#
# Dois modos, escolhidos por PDNS_DJANGO_DB_ENGINE:
#   "sqlite" (padrao) -- le um arquivo .sqlite3 direto (uso local/dev, e a
#       VPS3, que nao tem acesso de rede ao banco real e por isso le uma
#       copia sincronizada por SSH -- ver sync-django-db.service).
#   "mysql" -- conecta direto no MySQL/MariaDB do backend (uso na VPS1, que
#       roda o banco localmente). Se um dia o backend trocar de motor de
#       banco (ou de host) de novo, so mexe nessas variaveis de ambiente,
#       nao precisa mexer em codigo -- ver db/django_source.py.
DJANGO_DB_ENGINE = os.environ.get("PDNS_DJANGO_DB_ENGINE", "sqlite")

DJANGO_DB_PATH = os.environ.get(
    "PDNS_DJANGO_DB_PATH",
    str(Path(r"C:\Users\Micro\Documents\Scorpion\Controle parental terminal ADM\backend\db.sqlite3")),
)

# URL publica do endpoint de heartbeat no backend Django. Quando definido,
# touch_device_last_seen posta aqui ao inves de escrever direto no banco.
# E o modo correto em producao: o proxy le um SNAPSHOT local do backend e
# escrever nele nao propaga (a proxima sync sobrescreve).
BACKEND_HEARTBEAT_URL = os.environ.get(
    "PDNS_BACKEND_HEARTBEAT_URL",
    "https://controle.confiaro.com/iphone/heartbeat",
)

DJANGO_MYSQL_HOST = os.environ.get("PDNS_DJANGO_MYSQL_HOST", "127.0.0.1")
DJANGO_MYSQL_PORT = int(os.environ.get("PDNS_DJANGO_MYSQL_PORT", "3306"))
DJANGO_MYSQL_USER = os.environ.get("PDNS_DJANGO_MYSQL_USER", "")
DJANGO_MYSQL_PASSWORD = os.environ.get("PDNS_DJANGO_MYSQL_PASSWORD", "")
DJANGO_MYSQL_DATABASE = os.environ.get("PDNS_DJANGO_MYSQL_DATABASE", "controle_parental")

# Prefixo do device_identifier que marca um ChildDevice como iPhone (vs Android,
# que usa o ANDROID_ID cru sem prefixo). Precisa bater com IPHONE_PREFIX em
# core/iphone_views.py do backend.
DJANGO_IPHONE_PREFIX = "iphone-"

# --- Servidor DNS ---
DNS_BIND_HOST = os.environ.get("PDNS_DNS_HOST", "0.0.0.0")
DNS_BIND_PORT = int(os.environ.get("PDNS_DNS_PORT", "15353"))  # 53 em producao (precisa root/admin); 5353 colide com mDNS
DNS_UPSTREAM = os.environ.get("PDNS_UPSTREAM", "1.1.1.1")
DNS_UPSTREAM_PORT = int(os.environ.get("PDNS_UPSTREAM_PORT", "53"))
DNS_UPSTREAM_TIMEOUT = float(os.environ.get("PDNS_UPSTREAM_TIMEOUT", "3.0"))
# Fallback via DNS-over-HTTPS quando UDP/53 de saida estiver bloqueado (algumas
# redes/firewalls corporativos bloqueiam UDP/53 mas liberam HTTPS normal).
DNS_UPSTREAM_DOH_URL = os.environ.get("PDNS_UPSTREAM_DOH_URL", "https://cloudflare-dns.com/dns-query")

# IP publico do proxy (para onde apontamos dominios que precisam de inspecao/redirecionamento).
# Em producao = IP da VPS/no de borda. Em teste local = 127.0.0.1.
# So usado como resposta A (IPv4) -- generica, sem diferenciar dispositivo (fallback
# pra quando o cliente nao suporta IPv6). Ver IPV6_PROXY_PREFIX pra identificacao real.
PROXY_PUBLIC_IP = os.environ.get("PDNS_PROXY_IP", "127.0.0.1")

# Bloco IPv6 roteado pra VPS do proxy (ex: "2a02:4780:2d:d9c1::/48") -- cada
# dispositivo ganha um endereco unico e deterministico dentro desse bloco
# (ver dns_engine/device_addressing.py), e e assim que o proxy HTTP/TLS
# consegue saber de qual iPhone veio a conexao. Vazio = comportamento antigo
# (sem diferenciar dispositivo no proxy, so no DNS/DoH).
IPV6_PROXY_PREFIX = os.environ.get("PDNS_IPV6_PROXY_PREFIX") or None
IPV6_PROXY_IFACE = os.environ.get("PDNS_IPV6_PROXY_IFACE", "eth0")
# Se este processo deve rodar `ip addr add` de verdade (so faz sentido na
# maquina que realmente escuta o proxy -- VPS3, nao a VPS1 que so calcula
# qual endereco responder no DNS).
IPV6_ASSIGN_LOCALLY = os.environ.get("PDNS_IPV6_ASSIGN_LOCALLY", "false").lower() == "true"

# Acao padrao de bloqueio quando a regra nao especifica: "nxdomain" ou "sinkhole"
BLOCK_MODE = os.environ.get("PDNS_BLOCK_MODE", "nxdomain")
SINKHOLE_IP = os.environ.get("PDNS_SINKHOLE_IP", "0.0.0.0")

# Intervalo de recarga do cache de regras em memoria (segundos)
RULES_RELOAD_INTERVAL = float(os.environ.get("PDNS_RULES_RELOAD", "5.0"))

# SO PARA TESTES LOCAIS: enquanto o roteamento por dispositivo (token no DoH,
# Fase 4/5) nao existe, o DNS/proxy nao tem como saber de qual iPhone veio a
# consulta. Preenchendo isso (com o device_identifier gerado no painel
# /iphone/, ex: "iphone-a1b2c3d4...") o servidor passa a tratar TODA consulta
# sem token melhor identificado como se fosse desse dispositivo -- so pra dar
# pra testar o pipeline de verdade contra as regras cadastradas no painel.
# Deixe em branco em producao real (varios dispositivos, tokens de verdade).
DEV_DEVICE_TOKEN = os.environ.get("PDNS_DEV_DEVICE_TOKEN") or None

# --- Endpoint DoH (DNS-over-HTTPS) por dispositivo ---
# Roda em HTTP puro internamente; em producao fica atras de um reverse proxy
# (Caddy/Nginx) que termina o TLS publico com certificado real (Let's Encrypt)
# pra este dominio. Ver README para o roteiro de deploy.
DOH_PUBLIC_DOMAIN = os.environ.get("PDNS_DOH_DOMAIN", "controle.confiaro.com")
DOH_BIND_HOST = os.environ.get("PDNS_DOH_HOST", "127.0.0.1")
DOH_PORT = int(os.environ.get("PDNS_DOH_PORT", "8943"))

# --- Proxy HTTP (porta 80) e TLS (porta 443) ---
HTTP_PROXY_HOST = os.environ.get("PDNS_HTTP_HOST", "0.0.0.0")
HTTP_PROXY_PORT = int(os.environ.get("PDNS_HTTP_PORT", "18080"))  # 80 em producao; 8080 colide com Apache/XAMPP local
TLS_PROXY_HOST = os.environ.get("PDNS_TLS_HOST", "0.0.0.0")
TLS_PROXY_PORT = int(os.environ.get("PDNS_TLS_PORT", "8443"))    # 443 em producao
# Porta separada pro bind IPv6 -- em producao a VPS roda com IPv4 atras do
# nginx-stream-dispatcher em 127.0.0.1:8444, mas o bind IPv6 continua em
# [::]:443 porque o DoH devolve endereco IPv6 dedicado por device nessa
# porta (ver dns_engine/device_addressing.py). None = usa a mesma porta
# que IPv4.
TLS_PROXY_PORT_IPV6 = int(os.environ.get("PDNS_TLS_PORT_IPV6", "0")) or None

# --- Autoridade Certificadora propria (MITM seletivo) ---
CA_DIR = Path(os.environ.get("PDNS_CA_DIR", str(BASE_DIR / "ca" / "generated")))
CA_KEY_PATH = CA_DIR / "root_ca.key"
CA_CERT_PATH = CA_DIR / "root_ca.crt"
LEAF_CERT_CACHE_DIR = CA_DIR / "leaf_cache"
CA_ORG_NAME = os.environ.get("PDNS_CA_ORG", "Security Services")
CA_COMMON_NAME = os.environ.get("PDNS_CA_CN", "Security Root CA")

# Pagina de aviso para dominios bloqueados (quando servida via proxy)
BLOCK_PAGE_TITLE = "Acesso bloqueado"
BLOCK_PAGE_MESSAGE = "Este endereco foi bloqueado pelo modulo de seguranca."
