#!/bin/bash
# Sincroniza o arquivo de captura de conteudo (request/response) da VPS2
# (onde roda o proxy TLS/HTTP de verdade) pra um arquivo local, periodicamente.
# Usa uma chave SSH restrita -- so consegue rodar "cat parental.db" no
# destino, nada mais (restricao configurada no authorized_keys da VPS2).
# Mesmo principio do sync_django_db.sh que ja existe (so que na direcao
# contraria: aqui a gente PUXA da VPS2, la a VPS2 PUXA da VPS1).
set -u
DEST="/www/proxy_dns_iphone/data/synced_captured_content.db"
TMP="${DEST}.tmp"
mkdir -p "$(dirname "$DEST")"

while true; do
    if ssh -o StrictHostKeyChecking=no -o ConnectTimeout=10 -i /root/.ssh/id_ed25519_sync_capturedcontent root@31.97.143.46 > "$TMP" 2>/dev/null; then
        if [ -s "$TMP" ]; then
            mv "$TMP" "$DEST"
        fi
    fi
    sleep 15
done
