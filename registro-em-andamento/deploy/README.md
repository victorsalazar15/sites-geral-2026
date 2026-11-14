# Deploy na VPS - Consulta de Protocolo (Confea)

Guia para subir o servico de forma persistente em `/www/confea-teste-antes-producao`,
rodando dentro de um venv com gunicorn e gerenciado pelo systemd.

> Estes comandos sao executados por voce, na VPS. Nenhum deles foi rodado daqui.
> Ambiente de teste (antes de producao).

## 1. Enviar os arquivos do projeto para a VPS

Na sua maquina (ajuste o host/usuario da VPS). O destino ja esta definido:

```bash
rsync -av --delete \
  --exclude 'venv/' \
  --exclude '__pycache__/' \
  --exclude 'registros.db' \
  ./ USUARIO@HOST_DA_VPS:/www/confea-teste-antes-producao/
```

Observacao: `registros.db` fica de fora para nao sobrescrever os dados ja existentes
na VPS. No primeiro envio ele sera criado automaticamente ao iniciar o servico.

## 2. Criar o venv e instalar as dependencias (na VPS)

```bash
cd /www/confea-teste-antes-producao
python3 -m venv venv
venv/bin/pip install --upgrade pip
venv/bin/pip install -r requirements.txt
```

## 3. Definir a chave de sessao e instalar o servico

Gere uma chave secreta:

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

Copie o valor e edite `deploy/confea-teste.service`, substituindo
`TROQUE_POR_UMA_CHAVE_ALEATORIA`. Ajuste tambem `User=`/`Group=` se necessario.

Instale e ative (persistente: sobe no boot e reinicia se cair):

```bash
sudo cp /www/confea-teste-antes-producao/deploy/confea-teste.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now confea-teste.service
```

## 4. Verificar o servico

```bash
systemctl status confea-teste.service
curl -I http://127.0.0.1:7788/
```

## 5. Reverse proxy com nginx

O servico fica em `127.0.0.1:7788` (nao exposto direto). O nginx fica na frente.

```bash
sudo cp /www/confea-teste-antes-producao/deploy/nginx-confea-teste.conf \
  /etc/nginx/sites-available/confea-teste
sudo ln -s /etc/nginx/sites-available/confea-teste /etc/nginx/sites-enabled/
# server_name ja esta como confea.conselho.site; ajuste se o dominio mudar.
sudo nginx -t && sudo systemctl reload nginx
```

### HTTPS atras do Cloudflare

O dominio `confea.conselho.site` esta atras do Cloudflare (proxy "laranja"),
que ja entrega HTTPS ao visitante. Para a conexao Cloudflare -> VPS tambem ser
segura, o recomendado e:

1. No painel do Cloudflare, gerar um **Origin Certificate** (SSL/TLS -> Origin Server).
2. Instalar o certificado no nginx (bloco `listen 443 ssl`).
3. Definir o modo SSL/TLS do Cloudflare como **Full (strict)**.

Para um teste rapido, da para usar o modo **Flexible** (Cloudflare -> origem em
HTTP na porta 80), mantendo este arquivo como esta. Nao use Flexible em producao.

Observacao: `sudo certbot --nginx` costuma falhar com o proxy do Cloudflare
ligado (desafio HTTP-01). Prefira o Origin Certificate acima, ou use o plugin
DNS do certbot.

## Sobre o erro 502 (Bad Gateway)

Se o dominio responder "502 Bad gateway" (pagina do Cloudflare), significa que o
Cloudflare nao conseguiu falar com a origem. Verifique na VPS:

```bash
systemctl status confea-teste.service   # o gunicorn esta rodando?
sudo systemctl status nginx             # o nginx esta ativo?
curl -I http://127.0.0.1:7788/          # o app responde localmente?
```

O 502 desaparece quando o `confea-teste.service` e o nginx estiverem no ar.

## Atualizacoes futuras

Reenvie com o `rsync` do passo 1 e depois:

```bash
sudo systemctl restart confea-teste.service
```

## Notas

- O gunicorn escuta em `127.0.0.1:7788`. Para publicar na internet, coloque um
  reverse proxy (nginx) na frente apontando para essa porta. Mantendo em
  `127.0.0.1`, o app so e acessado via proxy, o que combina com o bloqueio de
  bots (robots.txt + X-Robots-Tag) ja aplicado no projeto.
- `app.run(debug=True)` so e usado ao rodar `python app.py` localmente. Em
  producao/teste na VPS quem serve e o gunicorn, sem debug.
