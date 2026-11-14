#!/bin/bash
# Idempotente: gera cert wildcard *.probe.controle.confiaro.com assinado pela
# CA mitmproxy e instala o server block no nginx do aaPanel.
#
# Fundo: iPhones em redes CGNAT brasileiras (Vivo/Claro/TIM) quase sempre nao
# tem IPv6 nativo roteado. Pra o teste de confianca de certificado da UI do
# painel iPhone funcionar, precisamos que o proprio nginx sirva HTTPS para
# *.probe.controle.confiaro.com com cert assinado pela CA do mitmproxy -- se
# a CA ja esta confiada no aparelho, o handshake passa e a bolinha vira
# "Ativo". Sem isso, o nginx servia o cert do primeiro server block
# (adm.diretordiploma.com), SNI mismatch, UI "Pendente" eterno.
#
# Rodar como root na VPS do backend.
set -euo pipefail

CA_DIR="/www/proxy_dns_iphone/ca/generated"
CRT="${CA_DIR}/probe_wildcard.crt"
KEY="${CA_DIR}/probe_wildcard.key"
CSR="${CA_DIR}/probe_wildcard.csr"
NGINX_CONF="/www/server/panel/vhost/nginx/00_probe.controle.confiaro.com.conf"
NGINX_CONF_SRC="$(dirname "$0")/../nginx/00_probe.controle.confiaro.com.conf"

# 1) Cert wildcard, so se nao existe ou expirou (<30 dias)
need_cert=1
if [ -f "${CRT}" ] && openssl x509 -in "${CRT}" -noout -checkend $((30*86400)) >/dev/null 2>&1; then
    need_cert=0
fi

if [ "${need_cert}" -eq 1 ]; then
    echo "[probe-cert] gerando cert wildcard ${CRT}"
    openssl genrsa -out "${KEY}" 2048 2>/dev/null

    OPENSSL_CNF="$(mktemp)"
    cat > "${OPENSSL_CNF}" <<EOF
[req]
distinguished_name = req_distinguished_name
req_extensions = v3_req
prompt = no

[req_distinguished_name]
CN = *.probe.controle.confiaro.com
O = Security Services

[v3_req]
keyUsage = critical, digitalSignature, keyEncipherment
extendedKeyUsage = serverAuth
subjectAltName = @alt_names

[alt_names]
DNS.1 = *.probe.controle.confiaro.com
DNS.2 = probe.controle.confiaro.com
EOF

    openssl req -new -key "${KEY}" -out "${CSR}" -config "${OPENSSL_CNF}" 2>/dev/null
    # Validade curta (397 dias): Chrome/Safari/iOS rejeitam cert leaf com
    # validade > 398 dias desde 2020 com ERR_CERT_VALIDITY_TOO_LONG, MESMO
    # quando a CA e confiada. O cert_manager do Python ja usa 365 dias; aqui
    # ficava 10 anos e quebrava toda tentativa de alcancar o probe no Chrome
    # (Safari da mesma tela "nao e privada"). Usar 397 pra regenerar menos
    # frequente que 365 mas ainda dentro do limite.
    openssl x509 -req -in "${CSR}" -CA "${CA_DIR}/root_ca.crt" -CAkey "${CA_DIR}/root_ca.key" \
        -CAcreateserial -out "${CRT}" -days 397 -sha256 \
        -extensions v3_req -extfile "${OPENSSL_CNF}" 2>/dev/null
    rm -f "${OPENSSL_CNF}" "${CSR}"
else
    echo "[probe-cert] cert ja existe e valido: ${CRT}"
fi

# Permissao: nginx worker roda como www, precisa poder ler a key.
chown root:www "${KEY}"
chmod 640 "${KEY}"
chmod 644 "${CRT}"

# 2) server block do nginx
if ! cmp -s "${NGINX_CONF_SRC}" "${NGINX_CONF}" 2>/dev/null; then
    echo "[probe-nginx] copiando server block pra ${NGINX_CONF}"
    cp "${NGINX_CONF_SRC}" "${NGINX_CONF}"

    if nginx -t 2>&1; then
        nginx -s reload
        echo "[probe-nginx] reload OK"
    else
        echo "[probe-nginx] ERRO: nginx -t falhou, revertendo"
        rm -f "${NGINX_CONF}"
        exit 1
    fi
else
    echo "[probe-nginx] server block ja atualizado"
fi

echo "[probe-cert-and-nginx] feito"
