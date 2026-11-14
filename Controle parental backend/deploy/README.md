# Deploy do painel em VPS nova

Automação idempotente — rodar várias vezes é seguro.

## Arquitetura em 2 camadas

```
Usuário --> Cloudflare --> VPS3 (frente, 187.77.243.126) --> VPS2 (backend, 31.97.143.46)
                           nginx proxy transparente         Django + daphne + túneis
                           esconde IP real da VPS2
```

**VPS2 (backend):** roda o painel Django, Gunicorn, Daphne (WebSocket), túneis SSH
reversos dos PCs monitorados. É a máquina real — contém DB, chaves SSH, segredos.
Setup com `setup-vps.sh`.

**VPS3 (frente):** só repassa requisições pra VPS2. Fica como camada de proteção;
se o Cloudflare cair ou vazar o IP de origem, a VPS2 continua escondida. Setup
com `setup-vps3-proxy.sh`.

**Cloudflare:** SSL/TLS mode = **Flexible** (CF conecta na porta 80 da VPS3) e
Network → WebSockets = **ON**.

## Pré-requisitos (base do sistema)

Instalar antes de rodar o setup:
- nginx (testado com aaPanel + nginx 1.24)
- Python 3.10+ e `python3-venv`
- Código do projeto em `/www/controle.confiaro.com/`
- venv em `/www/controle.confiaro.com/venv/` com as deps do `requirements.txt`
- Certificado SSL do domínio ativo (Let's Encrypt do aaPanel)

## Setup (uma linha)

```bash
sudo bash backend/deploy/setup-vps.sh
```

O script faz, de forma idempotente:
1. Cria usuário `tunel` com `.ssh/` 700 e `authorized_keys` 600
   (o OpenSSH recusa a chave do túnel se as permissões estiverem abertas)
2. Instala os serviços systemd `controle-confiaro.service` (gunicorn na 7000)
   e `controle-confiaro-ws.service` (daphne na 7002)
3. Adiciona `location /ws/` como include do vhost (sobrevive à regeneração do aaPanel)
4. Remove `http2` dos `listen 443` do nginx
   (nginx 1.24 não roteia upgrade WebSocket sobre HTTP/2)
5. Roda `migrate` e `collectstatic`
6. Valida e recarrega o nginx
7. Libera 22, 80, 443 no ufw

## 2 passos manuais (fora da VPS)

O script lembra no final:

1. **Firewall de nuvem do provedor** (Hostinger hPanel → Firewall, DigitalOcean,
   AWS Security Group, etc): liberar TCP **80** e **443**. O ufw do script é só
   o firewall interno do VPS; o firewall de borda do provedor é outra camada.

2. **Cloudflare → Network → WebSockets → ON** (uma vez por zona). Sem isso o
   Cloudflare remove o header `Upgrade` e o terminal nunca conecta.

## Trocar de VPS

1. Suba o código no novo VPS (`/www/controle.confiaro.com/`)
2. Monte o venv + deps
3. `sudo bash backend/deploy/setup-vps.sh`
4. Aponte o DNS/Cloudflare do domínio pro IP novo
5. Faça os 2 passos manuais acima no provedor novo

## Variáveis que podem precisar de ajuste

No topo do `setup-vps.sh`:
- `DOMAIN` — se mudar de domínio
- `APP_DIR` — se instalar em outro caminho
- `GUNICORN_PORT` / `DAPHNE_PORT` — se as portas colidirem com outros apps
- `NGINX_VHOST_DIR` — se usar nginx "puro" em vez de aaPanel
  (ex: `/etc/nginx/sites-enabled`)
