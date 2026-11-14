# Arquitetura do controle parental iPhone

> Deixado aqui pra sucessores (humanos ou agentes) entenderem o setup
> sem precisar refazer o diagnostico completo. Ver tambem o arquivo
> `scripts/setup_proxy_node.py` do repo proxy_dns_iphone, que faz toda
> a configuracao de um node novo em um comando.

## Arquitetura em 2 VPS

```
         +------------------+
         |     Cloudflare    |   (controle.confiaro.com + outros sites)
         +---------+---------+
                   |
        HTTP porta 80 origin
                   v
   +-------------------------------+     +-----------------------------+
   |   VPS proxy node              |     |   VPS backend                |
   |   (hoje VPS3: 187.77.243.126) |     |   (hoje VPS2: 31.97.143.46)  |
   |                                |     |                               |
   |  :80 nginx reverse proxy       +---->+  :80 nginx                    |
   |      proxy_pass http://VPS2    |     |     -> Django backend         |
   |                                |     |     -> DoH 127.0.0.1:8943     |
   |  :443 nginx stream dispatcher  |     |     -> 40+ sites hospedados   |
   |      ssl_preread SNI:          |     |                               |
   |      - zones VPS2 -> TCP:443   +---->+  :443 nginx multi-site        |
   |      - probe.*   -> local 8444 |     |      (Let's Encrypt propios)  |
   |      - estacio.* -> local 8443 |     |                               |
   |      - default   -> local 8444 |     |  DoH endpoint publico:        |
   |                                |     |   /dns-query/<token>          |
   |  :8443 nginx HTTP backend      |     |                               |
   |      (sites locais tipo        |     |  DoH responde A=VPS3 pra      |
   |       estacio.br.*)            |     |   dominios inspect/redirect   |
   |                                |     |                               |
   |  :8444 + [::]:443              |     |  sync-django-db.service       |
   |   Python redirect-tls          |     |   (exporta MySQL -> SQLite    |
   |   (MITM seletivo, gera cert    |     |    pra o snapshot sincronizar |
   |    mitmproxy dinamico por SNI, |     |    pra VPS proxy node)        |
   |    aplica regras do banco)     |     |                               |
   +-------------------------------+     +-----------------------------+
            ^
            |
    iPhone (com perfil .mobileconfig instalado:
      DoH -> controle.confiaro.com,
      CA mitmproxy confiada no sistema)
```

## Fluxo de uma request iPhone

1. iPhone consulta DoH em `controle.confiaro.com/dns-query/<token>`
   via Cloudflare -> VPS proxy porta 80 -> VPS backend porta 80 (loopback DoH)
2. DoH consulta banco Django (sincronizado localmente), decide:
   - `allow` -> forward pra upstream -> IP real do dominio
   - `block` -> NXDOMAIN
   - `inspect`/`redirect` -> A=187.77.243.126 (VPS proxy node)
3. Se ficou no proxy node, iPhone conecta em `187.77.243.126:443`
4. nginx stream dispatcher ve SNI, decide:
   - `*.probe.*` -> Python local (cert MITM wildcard do probe)
   - sites locais (estacio.*) -> nginx HTTP 127.0.0.1:8443
   - zones da VPS backend -> passthrough TCP pra VPS2:443
     (preserva cert Let's Encrypt original do site)
   - default -> Python local em 127.0.0.1:8444
5. Python redirect-tls gera cert MITM dinamico pelo SNI pedido (validade
   365 dias, abaixo do limite 398 do Chrome/Safari), aplica regra do
   banco Django (block/redirect/inspect com path), serve HTTP response

## Provisionar uma VPS proxy node nova (tudo num comando)

```bash
# NA MAQUINA DE ADMIN (ou com acesso SSH as duas VPSs):
# 1) Gera chave compartilhada se nao tiver
ssh-keygen -t ed25519 -f ~/.ssh/proxynode -C proxynode

# 2) Autoriza em ambas VPSs
ssh-copy-id -i ~/.ssh/proxynode.pub root@<IP-VPS-backend>
ssh-copy-id -i ~/.ssh/proxynode.pub root@<IP-nova-VPS-proxy-node>

# 3) Copia o codigo pra VPS nova
rsync -az -e "ssh -i ~/.ssh/proxynode" \
      /www/proxy_dns_iphone/ \
      root@<IP-nova-VPS-proxy-node>:/www/proxy_dns_iphone/

# 4) Copia a chave de pull pra la (o sync usa ela)
scp -i ~/.ssh/proxynode ~/.ssh/proxynode \
    root@<IP-nova-VPS-proxy-node>:/root/.ssh/pull_from_backend

# 5) Roda o setup la
ssh -i ~/.ssh/proxynode root@<IP-nova-VPS-proxy-node> \
    "cd /www/proxy_dns_iphone && \
     python3 scripts/setup_proxy_node.py --backend-host <IP-VPS-backend>"
```

Depois, **NA VPS BACKEND**, edita `/etc/systemd/system/doh-confiaro.service`
pra apontar pro IP da nova VPS proxy node:

```
Environment=PDNS_PROXY_IP=<IP-nova-VPS-proxy-node>
```

E recarrega:

```bash
systemctl daemon-reload && systemctl restart doh-confiaro
```

## Por que existe esta separacao (historico)

Em dez/2026 a infra tinha backend Django + proxy TLS na MESMA VPS2, mas
VPS2 roda aaPanel com ~40 sites hospedados em nginx ocupando porta 443.
O Python redirect-tls nao conseguia bindar 443 (conflito) e ia pra
`host=skip`, so IPv6. iPhones em CGNAT brasileiro (Vivo/Claro/TIM sem
IPv6 nativo roteado) caiam no IPv4 do nginx, pegavam o primeiro cert
alfabetico (que nao bate com o SNI pedido) e o navegador recusava a
conexao -- bloqueio/redirect nunca chegava.

Alem disso, Chrome/Safari/iOS rejeitam cert leaf com validade maior que
398 dias desde 2020 com `ERR_CERT_VALIDITY_TOO_LONG` MESMO quando a CA
e confiada -- o cert wildcard do probe estava sendo gerado com 10 anos
(`-days 3650`) e quebrava toda tentativa de alcancar o probe.

## Arquivos-chave na VPS proxy node

```
/www/proxy_dns_iphone/                 (codigo + venv + CA + data)
    scripts/setup_proxy_node.py        (este setup, idempotente)
    scripts/ensure_probe_cert_and_nginx.sh (regera cert wildcard probe)
    dns_engine/resolver.py             (regra de bloqueio Private Relay)
    proxy/tls_proxy.py                 (nucleo do MITM seletivo)
    proxy/cert_manager.py              (gera leaf certs dinamicos)
    ca/generated/                      (CA mitmproxy + leaf_cache)
    data/synced_django.db              (snapshot do banco, auto-sync)

/etc/nginx/nginx.conf                  (tem bloco stream {} include)
/etc/nginx/sites-enabled/proxy         (reverse proxy porta 80)
/etc/nginx/stream.d/sni_dispatch.conf  (dispatcher porta 443)
/etc/nginx/conf.d/*.conf               (sites locais, se houver)

/etc/systemd/system/redirect-tls.service                   (Python TLS)
/etc/systemd/system/sync-django-db-from-backend.service    (sync banco)
/etc/systemd/system/sync-django-db-from-backend.timer      (schedule)

/root/.ssh/pull_from_backend          (chave SSH pra puxar da VPS backend)
```

## Comandos uteis

```bash
# Logs do Python redirect-tls
journalctl -u redirect-tls -f

# Logs do stream dispatcher
tail -f /var/log/nginx/stream-sni-dispatch.access.log
tail -f /var/log/nginx/stream-sni-dispatch.error.log

# Forcar sync banco Django agora (sem esperar o timer)
systemctl start sync-django-db-from-backend.service

# Rodar setup de novo (idempotente)
cd /www/proxy_dns_iphone && python3 scripts/setup_proxy_node.py \
    --backend-host <IP-VPS-backend>

# Testar SNI dispatch
openssl s_client -connect 127.0.0.1:443 -servername <alguma-coisa> </dev/null
```

## Private Relay (importante)

iOS Safari usa iCloud Private Relay (`mask.icloud.com`, `mask-h2.icloud.com`,
`gateway.fe2.apple-dns.net`, `apple-native-relay.apple.com`, variantes
regionais). Se o Relay fica ativo, Safari **bypassa o DoH do perfil** e
nada do controle parental funciona no navegador.

A funcao `_is_private_relay_bootstrap_domain` em `dns_engine/resolver.py`
retorna NXDOMAIN pra todos esses dominios (mecanismo oficial que a Apple
documenta pra desligar Private Relay em redes empresariais). O resolver
NAO bloqueia `gateway.icloud.com` -- isso quebraria iCloud Drive.

Se ainda sim o Safari nao desliga Relay automaticamente, pode ser cache
DNS do iOS. User precisa desconectar/reconectar WiFi.
