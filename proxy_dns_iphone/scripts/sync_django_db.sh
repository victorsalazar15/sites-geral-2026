#!/bin/bash
# Exporta o banco Django pra um SQLite local, periodicamente, pra o proxy
# DNS/DoH consumir em modo read-only.
#
# Versao antiga: SSH pra VPS1 antiga com cat db.sqlite3. Essa VPS
# morreu em nov/2026, e o backend migrou pro MySQL da mesma VPS onde este
# proxy roda. A versao atual roda um management command do Django LOCAL
# que exporta direto do MySQL pra SQLite (atomico, via tempfile + rename).
#
# O comando export_proxy_db ja copia pra /www/proxy_dns_iphone/data/synced_django.db,
# entao nao precisa de staging separado aqui.

set -u

BACKEND_DIR="/www/controle.confiaro.com"
VENV_PY="${BACKEND_DIR}/venv/bin/python"
DEST="/www/proxy_dns_iphone/data/synced_django.db"
INTERVAL_SECONDS="${PDNS_SYNC_INTERVAL:-15}"

if [ ! -x "${VENV_PY}" ]; then
    echo "ERRO: ${VENV_PY} nao existe ou nao e executavel" >&2
    exit 1
fi

while true; do
    (cd "${BACKEND_DIR}" && "${VENV_PY}" manage.py export_proxy_db --output "${DEST}") \
        >/dev/null 2>&1 || echo "[$(date -Iseconds)] export_proxy_db falhou (manage.py command exit != 0)" >&2
    sleep "${INTERVAL_SECONDS}"
done
