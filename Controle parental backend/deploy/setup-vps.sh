#!/usr/bin/env bash
#
# Setup idempotente da VPS para o painel controle.confiaro.com.
#
# Objetivo: trocar de VPS deve ser "subir o codigo + rodar este script".
# Ele reaplica tudo que o painel e o terminal remoto precisam, inclusive as
# correcoes que custaram caro pra descobrir:
#   - permissoes SSH do usuario do tunel (OpenSSH recusa a chave se a ACL
#     estiver aberta, e o tunel nunca autentica)
#   - location /ws/ apontando pro daphne (WebSocket do terminal)
#   - HTTP/2 desligado na 443 (nginx 1.24 NAO roteia WebSocket sobre HTTP/2;
#     com o Cloudflare na frente, isso e imperceptivel pro visitante)
#   - servicos systemd do gunicorn (HTTP) e do daphne (WebSocket)
#
# PRE-REQUISITOS (base, assumidos ja instalados):
#   - nginx (testado com aaPanel + nginx 1.24)
#   - python3 e o venv em $APP_DIR/venv com as dependencias instaladas
#   - o codigo Django ja presente em $APP_DIR
#
# PASSOS MANUAIS (uma vez por dominio, fora da VPS - o script lembra no fim):
#   1. Firewall de nuvem do provedor (Hostinger/etc): liberar portas 80 e 443
#   2. Cloudflare -> Network -> WebSockets -> ON
#      (sem isso o Cloudflare remove o header Upgrade e o terminal nunca conecta)
#
# Uso:  sudo bash setup-vps.sh
#
set -euo pipefail

# ============ CONFIG (ajuste ao trocar de dominio/VPS) ============
DOMAIN="controle.confiaro.com"
APP_DIR="/www/${DOMAIN}"
VENV="${APP_DIR}/venv"
DJANGO_MODULE="config"              # pacote com wsgi.py / asgi.py / settings.py
GUNICORN_PORT=7000
DAPHNE_PORT=7002
GUNICORN_WORKERS=3
TUNNEL_USER="tunel"
APP_VERIFICATION_CODE="SCORPION-PARENTAL-V1"
# Caminhos do nginx do aaPanel (ajuste se usar nginx "puro"):
NGINX_BIN="/www/server/nginx/sbin/nginx"
NGINX_VHOST_DIR="/www/server/panel/vhost/nginx"
NGINX_EXT_DIR="${NGINX_VHOST_DIR}/extension/${DOMAIN}"
# ==================================================================

log(){ echo "[setup] $*"; }
die(){ echo "[setup][ERRO] $*" >&2; exit 1; }

[ "$(id -u)" -eq 0 ] || die "rode como root (sudo bash setup-vps.sh)"

# ---------- 1. Usuario do tunel + SSH com permissoes corretas ----------
# O backend (/api/tunnel/register/) grava a pubkey do PC em
# /home/$TUNNEL_USER/.ssh/authorized_keys. O OpenSSH so aceita a conexao se
# o .ssh for 700 e o authorized_keys 600 - senao recusa por "bad ownership".
if ! id "$TUNNEL_USER" &>/dev/null; then
    useradd -m -s /bin/bash "$TUNNEL_USER"
    log "usuario '$TUNNEL_USER' criado"
else
    log "usuario '$TUNNEL_USER' ja existe"
fi
TUNNEL_HOME="$(getent passwd "$TUNNEL_USER" | cut -d: -f6)"
install -d -m 700 -o "$TUNNEL_USER" -g "$TUNNEL_USER" "${TUNNEL_HOME}/.ssh"
touch "${TUNNEL_HOME}/.ssh/authorized_keys"
chown "$TUNNEL_USER:$TUNNEL_USER" "${TUNNEL_HOME}/.ssh/authorized_keys"
chmod 600 "${TUNNEL_HOME}/.ssh/authorized_keys"
chmod 700 "${TUNNEL_HOME}"
log "SSH do '$TUNNEL_USER': .ssh 700, authorized_keys 600"
log "  (uid do tunel = $(id -u "$TUNNEL_USER"); o backend espera esse uid em TUNNEL_UID_GID)"

# ---------- 2. Servicos systemd (gunicorn HTTP + daphne WebSocket) ----------
COMMON_ENV="Environment=DJANGO_DEBUG=false
Environment=DJANGO_ALLOWED_HOSTS=${DOMAIN},127.0.0.1,localhost
Environment=CSRF_TRUSTED_ORIGINS=https://${DOMAIN}
Environment=APP_VERIFICATION_CODE=${APP_VERIFICATION_CODE}"

cat > /etc/systemd/system/controle-confiaro.service <<EOF
[Unit]
Description=Django ${DOMAIN} (gunicorn)
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=${APP_DIR}
${COMMON_ENV}
ExecStart=${VENV}/bin/gunicorn ${DJANGO_MODULE}.wsgi:application --bind 127.0.0.1:${GUNICORN_PORT} --workers ${GUNICORN_WORKERS} --access-logfile - --error-logfile -
Restart=always
RestartSec=5
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF

cat > /etc/systemd/system/controle-confiaro-ws.service <<EOF
[Unit]
Description=Daphne WebSocket (${DOMAIN} terminal remoto)
After=network.target controle-confiaro.service

[Service]
Type=simple
User=root
WorkingDirectory=${APP_DIR}
${COMMON_ENV}
ExecStart=${VENV}/bin/daphne -b 127.0.0.1 -p ${DAPHNE_PORT} ${DJANGO_MODULE}.asgi:application
Restart=always
RestartSec=5
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable --now controle-confiaro.service controle-confiaro-ws.service
log "servicos gunicorn (:$GUNICORN_PORT) e daphne (:$DAPHNE_PORT) ativos"

# ---------- 3. location /ws/ via include de extension do aaPanel ----------
# Fica num include separado pra sobreviver quando o aaPanel regenera o vhost.
# So adiciona se ainda nao houver um /ws/ em lugar nenhum (evita duplicata).
install -d "$NGINX_EXT_DIR"
VHOST="${NGINX_VHOST_DIR}/${DOMAIN}.conf"
if grep -rqsE 'location[[:space:]]+/ws/' "$VHOST" "${NGINX_EXT_DIR}"/*.conf 2>/dev/null; then
    log "location /ws/ ja existe - mantido"
else
    cat > "${NGINX_EXT_DIR}/websocket.conf" <<EOF
# WebSocket do terminal remoto -> daphne (gerado por setup-vps.sh)
location /ws/ {
    proxy_pass http://127.0.0.1:${DAPHNE_PORT};
    proxy_http_version 1.1;
    proxy_set_header Upgrade \$http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_set_header Host \$host;
    proxy_set_header X-Real-IP \$remote_addr;
    proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto \$scheme;
    proxy_read_timeout 86400;
    proxy_send_timeout 86400;
}
EOF
    log "location /ws/ instalado em extension"
fi

# ---------- 4. Desligar HTTP/2 em todos os listen 443 ----------
# nginx 1.24 nao encaminha o upgrade WebSocket quando a conexao e HTTP/2.
# Com o Cloudflare na frente, o visitante continua recebendo HTTP/2 e /3;
# so a conversa interna Cloudflare<->origin passa a HTTP/1.1 (imperceptivel).
H2_CHANGED=0
for f in "${NGINX_VHOST_DIR}"/*.conf; do
    [ -f "$f" ] || continue
    if grep -qE 'listen[^;]*443[^;]*http2' "$f"; then
        sed -i -E '/listen[^;]*443/ s/ http2//' "$f"
        H2_CHANGED=1
    fi
done
if [ "$H2_CHANGED" = 1 ]; then
    log "HTTP/2 desativado nos listen 443"
else
    log "HTTP/2 ja estava desativado na 443"
fi

# ---------- 5. Migracoes + static (best-effort) ----------
if [ -x "${VENV}/bin/python" ] && [ -f "${APP_DIR}/manage.py" ]; then
    ( cd "$APP_DIR" \
        && DJANGO_DEBUG=false "${VENV}/bin/python" manage.py migrate --noinput \
        && DJANGO_DEBUG=false "${VENV}/bin/python" manage.py collectstatic --noinput ) \
        && log "migrate + collectstatic ok" \
        || log "aviso: migrate/collectstatic falhou (rode manualmente)"
else
    log "aviso: venv ou manage.py nao encontrado - pulei migrate/collectstatic"
fi

# ---------- 6. nginx test + reload ----------
"$NGINX_BIN" -t && "$NGINX_BIN" -s reload
log "nginx testado e recarregado"

# ---------- 7. Firewall local (ufw), best-effort ----------
if command -v ufw &>/dev/null; then
    ufw allow 22/tcp  >/dev/null 2>&1 || true
    ufw allow 80/tcp  >/dev/null 2>&1 || true
    ufw allow 443/tcp >/dev/null 2>&1 || true
    log "ufw: 22/80/443 liberadas"
fi

echo
log "=== setup concluido ==="
echo
echo ">> FALTAM 2 PASSOS MANUAIS (fora da VPS, uma vez):"
echo "   1. Firewall de NUVEM do provedor (ex: Hostinger hPanel -> Firewall):"
echo "      liberar TCP 80 e 443. O ufw acima e so o firewall interno."
echo "   2. Cloudflare -> dominio ${DOMAIN#*.} -> Network -> WebSockets -> ON."
echo "      Sem isso o Cloudflare remove o Upgrade e o terminal nao conecta."
echo
