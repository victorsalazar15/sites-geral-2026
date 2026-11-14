#!/usr/bin/env bash
#
# Setup idempotente da VPS "front" (VPS3) que fica entre Cloudflare e a VPS2.
#
# Arquitetura:
#   Usuario -> Cloudflare -> VPS3 (frente, nginx proxy) -> VPS2 (backend real)
#
# Objetivo da VPS3: esconder o IP real da VPS2. O Cloudflare pode cair/vazar
# e a VPS2 continua escondida atras dessa camada.
#
# ESTE SCRIPT RODA NA VPS3. Reaplica a config nginx que repassa TODO o
# trafego pra VPS2 e, essencial, repassa WebSocket corretamente -- sem a
# config abaixo o nginx remove o header Upgrade e o terminal remoto nao
# conecta.
#
# PRE-REQUISITOS:
#   - nginx instalado
#   - VPS2 acessivel na porta 80 pelo IP interno
#
# Uso:  sudo bash setup-vps3-proxy.sh
#
set -euo pipefail

# ============ CONFIG (ajuste ao trocar VPS2) ============
VPS2_IP="${VPS2_IP:-31.97.143.46}"       # IP da VPS2 (backend real)
RATE_LIMIT="${RATE_LIMIT:-10r/s}"        # limite anti-flood por IP cliente
# ========================================================

log(){ echo "[vps3] $*"; }
die(){ echo "[vps3][ERRO] $*" >&2; exit 1; }

[ "$(id -u)" -eq 0 ] || die "rode como root"
command -v nginx &>/dev/null || die "nginx nao instalado (apt install nginx)"

# ---------- Backup do config atual ----------
if [ -f /etc/nginx/sites-enabled/proxy ]; then
    BAK="/root/proxy.bak-$(date +%s)"
    cp /etc/nginx/sites-enabled/proxy "$BAK"
    log "backup salvo em $BAK"
fi

# ---------- Config nginx: proxy transparente + WebSocket ----------
# IMPORTANTE: o bloco 'map' abaixo e a chave do WebSocket. Sem ele, o
# header 'Connection' sai como "" e o nginx engole o Upgrade. Com ele,
# quando o cliente manda 'Connection: Upgrade' + 'Upgrade: websocket',
# a VPS3 repassa fielmente pra VPS2 (que roteia pro daphne).
cat > /etc/nginx/sites-enabled/proxy <<EOF
# Rate limit anti-flood
limit_req_zone \$binary_remote_addr zone=global:10m rate=${RATE_LIMIT};

# WebSocket upgrade map: Connection depende do Upgrade do cliente
map \$http_upgrade \$connection_upgrade {
    default upgrade;
    ''      '';
}

server {
    listen 80 default_server;
    listen [::]:80 default_server;

    server_name _;

    real_ip_header CF-Connecting-IP;
    server_tokens off;

    location / {
        limit_req zone=global burst=20 nodelay;

        proxy_pass http://${VPS2_IP};

        proxy_http_version 1.1;
        proxy_set_header Upgrade \$http_upgrade;
        proxy_set_header Connection \$connection_upgrade;

        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;

        proxy_read_timeout 86400s;
        proxy_send_timeout 86400s;
        proxy_connect_timeout 60s;
    }
}
EOF

# ---------- CUIDADO comum: nginx inclui TUDO em sites-enabled/*, inclusive
# arquivos .bak -- e quebra com "limit_req_zone already bound". Mover
# qualquer backup pra fora da pasta.
find /etc/nginx/sites-enabled/ -maxdepth 1 -type f \! -name proxy -exec mv {} /root/ \;

# ---------- Testar e recarregar ----------
nginx -t && nginx -s reload
log "nginx testado e recarregado"

echo
log "=== setup VPS3 concluido ==="
echo
echo ">> LEMBRETE: a zona do dominio no Cloudflare precisa de:"
echo "   1. SSL/TLS mode = Flexible (porque VPS3 so escuta porta 80)"
echo "   2. Network -> WebSockets = ON"
