#!/usr/bin/env bash
# Sincroniza esta pasta local com o site na VPS e reinicia o servico.
#
# Uso:   bash deploy.sh
#
# Sobe APENAS app.py, templates/ e static/. Nao toca em venv/, .env, nem em
# nada que o aaPanel criou (404.html, .well-known, .user.ini). O .env com a
# senha do banco fica so na VPS, de proposito: nunca sobe daqui.
set -euo pipefail

CHAVE="$HOME/.ssh/id_ed25519_claude_acaibank"
PORTA=20203
ALVO="root@101.99.84.230"
REMOTO="/www/haia.diretordiploma.com"
SERVICO="haia"

AQUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$AQUI"

# sshv: comando remoto SEM stdin (-n). Sem o -n, o ssh engole a entrada do
# `while read` do loop de static/ e so o primeiro arquivo e enviado.
sshv() { ssh -n -o BatchMode=yes -o IdentitiesOnly=yes -i "$CHAVE" -p "$PORTA" "$ALVO" "$@"; }
# sshin: comando remoto que RECEBE um arquivo pela entrada padrao.
sshin() { ssh -o BatchMode=yes -o IdentitiesOnly=yes -i "$CHAVE" -p "$PORTA" "$ALVO" "$1" < "$2"; }
enviar() { sshin "cat > $2" "$1"; echo "  enviado: $1"; }

echo "==> Enviando arquivos"
sshv "mkdir -p $REMOTO/templates $REMOTO/static/img"
enviar app.py "$REMOTO/app.py"
enviar templates/index.html "$REMOTO/templates/index.html"

mapfile -t ARQUIVOS < <(find static -type f | sed 's|\\|/|g')
for f in "${ARQUIVOS[@]}"; do
  sshv "mkdir -p $REMOTO/$(dirname "$f")"
  sshin "cat > $REMOTO/$f" "$f"
  echo "  enviado: $f"
done

echo "==> Ajustando permissoes"
sshv "chmod 644 $REMOTO/app.py $REMOTO/templates/index.html; chmod 644 $REMOTO/static/img/* 2>/dev/null || true; chmod 600 $REMOTO/.env"

echo "==> Reiniciando $SERVICO"
sshv "systemctl restart $SERVICO"
sleep 3

echo "==> Verificando"
sshv "systemctl is-active $SERVICO"
sshv "curl -sk -o /dev/null -w 'pagina HTTP %{http_code}\n' -H 'Host: haia.diretordiploma.com' https://127.0.0.1/"
sshv "curl -s http://127.0.0.1:2527/saude"
echo
echo "==> Conferindo que o codigo-fonte continua bloqueado"
for p in /app.py /.env /templates/index.html; do
  sshv "printf '  %-24s %s\n' '$p' \"\$(curl -sk -o /dev/null -w '%{http_code}' -H 'Host: haia.diretordiploma.com' https://127.0.0.1$p)\""
done

echo
echo "Pronto: https://haia.diretordiploma.com"
