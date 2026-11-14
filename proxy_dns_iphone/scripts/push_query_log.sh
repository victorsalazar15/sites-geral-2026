#!/bin/bash
# Empurra pro backend (VPS2 31.97.143.46, onde roda o painel Django) so as linhas NOVAS do log de
# trafego real desta VPS (query_log, tabela local, GB de tamanho, escrita o
# tempo inteiro pelos processos redirect-tls/redirect-http) -- ao contrario
# de push_captured_content.sh (tabela pequena, manda ela inteira a cada
# ciclo), aqui isso seria inviavel: query_log tem milhoes de linhas. Em vez
# disso, manda so as linhas com id maior que o ultimo ja enviado (cursor
# salvo em disco), em lotes pequenos, como um INSERT OR IGNORE que o backend
# executa direto contra o banco dele (comando fixo restrito na chave SSH,
# ver /root/.ssh/authorized_keys no backend -- so aceita SQL, nunca shell).
#
# Por que este log importa: e o UNICO lugar que sabe o path/query real de
# uma requisicao -- o log de DNS do backend (dns_engine/server.py, doh/server.py)
# nunca viu nada alem do dominio, porque resolucao de DNS nao carrega path
# nenhum. So depois que a conexao chega aqui (porque o DNS mandou pra
# 'inspect') e que o proxy le o HTTP de verdade e sabe a URL completa.
set -u
SRC="/www/proxy_dns_iphone/data/parental.db"
CURSOR="/www/proxy_dns_iphone/data/query_log_push_cursor.txt"
DUMP="/www/proxy_dns_iphone/data/query_log_push_batch.sql"
LOCK="/tmp/push_query_log.lock"
BATCH_SIZE=2000
SSH_KEY="/root/.ssh/id_ed25519_push_querylog"
SSH_TARGET="root@31.97.143.46"
SSH_PORT=22

push_batch() {
    (
        flock -n 9 || exit 0
        [ -f "$SRC" ] || exit 0

        if [ ! -f "$CURSOR" ]; then
            # Primeira vez rodando -- nao manda os milhoes de linhas
            # historicas, so comeca a sincronizar dai pra frente.
            sqlite3 -readonly "$SRC" "SELECT COALESCE(MAX(id), 0) FROM query_log;" > "$CURSOR"
        fi
        LAST_ID=$(cat "$CURSOR")

        rm -f "$DUMP"
        sqlite3 -readonly "$SRC" <<SQL > "$DUMP" 2>/dev/null
.mode insert query_log
SELECT id, ts, domain, path, qtype, decision, detail, response_ms
FROM query_log
WHERE id > $LAST_ID
ORDER BY id
LIMIT $BATCH_SIZE;
SQL
        if [ ! -s "$DUMP" ]; then
            rm -f "$DUMP"
            exit 0
        fi

        NEW_LAST_ID=$(grep -o '^INSERT INTO query_log VALUES([0-9]*' "$DUMP" | tail -1 | grep -o '[0-9]*$')
        if [ -z "$NEW_LAST_ID" ]; then
            rm -f "$DUMP"
            exit 0
        fi

        # sqlite3 .mode insert gera "INSERT INTO query_log VALUES(...)" puro
        # -- troca pra OR IGNORE, senao um reenvio (rede caiu no meio do
        # ultimo lote antes de avancar o cursor) quebra em PRIMARY KEY.
        sed -i 's/^INSERT INTO query_log/INSERT OR IGNORE INTO query_log/' "$DUMP"

        if cat "$DUMP" | ssh -o MACs=hmac-sha2-256 -o StrictHostKeyChecking=no -o ConnectTimeout=15 \
            -p "$SSH_PORT" -i "$SSH_KEY" "$SSH_TARGET" > /dev/null 2>&1; then
            echo "$NEW_LAST_ID" > "$CURSOR"
        fi
        rm -f "$DUMP"
    ) 9>"$LOCK"
}

while true; do
    # Manda em lotes ate esvaziar o atraso (sem isso, um pico de trafego
    # deixaria o cursor sempre alguns lotes atras do que ja existe).
    while true; do
        BEFORE=$(cat "$CURSOR" 2>/dev/null || echo 0)
        push_batch
        AFTER=$(cat "$CURSOR" 2>/dev/null || echo 0)
        [ "$AFTER" = "$BEFORE" ] && break
        sleep 1
    done
    sleep 15
done
