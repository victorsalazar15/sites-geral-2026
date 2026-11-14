#!/bin/bash
# Empurra o arquivo local de captura de conteudo (request/response) pro
# backend (VPS2 31.97.143.46, onde roda o painel Django), periodicamente.
# Roda aqui na VPS proxy e empurra pro backend -- a chave do lado do backend
# e restrita a um comando fixo de escrita, nunca de leitura/execucao livre
# (mesmo principio do push_query_log.sh).
set -u
SRC="/www/proxy_dns_iphone/data/parental.db"
EXPORT="/www/proxy_dns_iphone/data/captured_content_export.db"
EXPORT_TMP="${EXPORT}.tmp"
DUMP_SQL="${EXPORT}.sql"
LOCK="/tmp/push_captured_content.lock"

# NAO manda o parental.db inteiro -- esse arquivo e o banco AO VIVO do
# proxy (query_log de todo mundo, GB de tamanho, sendo escrito o tempo
# inteiro pelos processos redirect-tls/redirect-http). Copiar ele cru
# enquanto esta sendo escrito e lento e da resultado inconsistente. Em vez
# disso, exporta so a tabela captured_content (pequena, so os dominios com
# captura ligada) pra um arquivo novo e pequeno a cada ciclo -- mesmo
# principio do db/mysql_mirror.py, que tambem exporta so o necessario em
# vez de copiar o banco de producao inteiro.
#
# flock evita dois exports/envios rodando ao mesmo tempo.
while true; do
    (
        flock -n 9 || exit 0
        if [ -f "$SRC" ]; then
            rm -f "$EXPORT_TMP" "$DUMP_SQL"
            if sqlite3 -readonly "$SRC" ".dump captured_content" > "$DUMP_SQL" 2>/dev/null \
                && sqlite3 "$EXPORT_TMP" < "$DUMP_SQL" 2>/dev/null; then
                mv "$EXPORT_TMP" "$EXPORT"
                cat "$EXPORT" | ssh -o MACs=hmac-sha2-256 -o StrictHostKeyChecking=no -o ConnectTimeout=15 \
                    -p 22 -i /root/.ssh/id_ed25519_push_capturedcontent root@31.97.143.46 \
                    > /dev/null 2>&1
            fi
            rm -f "$DUMP_SQL"
        fi
    ) 9>"$LOCK"
    sleep 30
done
