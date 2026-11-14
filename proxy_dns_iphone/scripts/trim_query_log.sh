#!/bin/bash
# Mantem a tabela query_log de um banco sqlite limitada a um numero maximo
# de linhas -- sem isso ela cresce pra sempre (chegou a 10.7 milhoes de
# linhas / 2GB na VPS2 em 8 dias, boa parte nem trafego de iPhone monitorado
# de verdade, so trafego alheio passando pela porta 80/443 dessa VPS). Log
# de trafego e coisa de auditoria recente, nao precisa de historico
# permanente -- quando passa do limite, apaga as mais antigas e mantem as
# mais novas.
#
# Uso: trim_query_log.sh <caminho-do-banco> [max_rows]
set -u
DB="${1:?uso: trim_query_log.sh <caminho-do-banco> [max_rows]}"
MAX_ROWS="${2:-300000}"
LOCK="/tmp/trim_query_log_$(basename "$DB").lock"

while true; do
    (
        flock -n 9 || exit 0
        if [ -f "$DB" ]; then
            COUNT=$(sqlite3 -cmd "PRAGMA busy_timeout=5000;" "$DB" "SELECT COUNT(*) FROM query_log;" 2>/dev/null || echo 0)
            if [ "${COUNT:-0}" -gt "$MAX_ROWS" ] 2>/dev/null; then
                sqlite3 -cmd "PRAGMA busy_timeout=5000;" "$DB" "DELETE FROM query_log WHERE id <= (SELECT MAX(id) - $MAX_ROWS FROM query_log);" 2>/dev/null
            fi
        fi
    ) 9>"$LOCK"
    sleep 300
done
