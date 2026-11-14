#!/bin/bash
# Backup diario do banco SQLite e dos uploads da inscricao CRF/MG.
#
# Usa `sqlite3 .backup` (nao um simples `cp`) porque isso funciona de forma
# segura mesmo com o app rodando e escrevendo no banco ao mesmo tempo --
# um `cp` direto no .sqlite3 pode copiar o arquivo pela metade.
#
# Mantem os ultimos $DIAS_RETENCAO dias de backup e apaga o resto, pra nao
# encher o disco. Ajuste PROJETO_DIR/BACKUP_DIR se o caminho na VPS for
# diferente.

set -euo pipefail

PROJETO_DIR="/www/CRF-MG"
BACKUP_DIR="/www/backups/crf-mg"
DIAS_RETENCAO=14
DATA=$(date +%Y%m%d_%H%M%S)

mkdir -p "$BACKUP_DIR"

sqlite3 "$PROJETO_DIR/instance/crfmg.sqlite3" ".backup '$BACKUP_DIR/crfmg_$DATA.sqlite3'"
tar -czf "$BACKUP_DIR/uploads_$DATA.tar.gz" -C "$PROJETO_DIR" uploads

find "$BACKUP_DIR" -name "crfmg_*.sqlite3" -mtime +$DIAS_RETENCAO -delete
find "$BACKUP_DIR" -name "uploads_*.tar.gz" -mtime +$DIAS_RETENCAO -delete

echo "[$(date '+%Y-%m-%d %H:%M:%S')] Backup concluido: crfmg_$DATA.sqlite3 + uploads_$DATA.tar.gz"
