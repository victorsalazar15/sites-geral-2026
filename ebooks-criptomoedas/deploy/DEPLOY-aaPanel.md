# Deploy no aaPanel - raphaelsouzaadvocacia.adv.br

## Visao geral
Arquitetura em producao:

    Visitante -> nginx (aaPanel) -> proxy reverso -> gunicorn (127.0.0.1:8000) -> Flask

- Pasta do site: `/www/raphaelsouzaadvocacia.adv.br`
- O `venv` e o banco `leads.db` ficam DENTRO dessa pasta, para entrar no backup.
- A fonte-da-verdade do `.service` e do `.conf` do proxy fica em `deploy/`
  (dentro da pasta do site), tambem coberta pelo backup.

---

## 0. Dominio (Registro.br)
1. Registrar `raphaelsouzaadvocacia.adv.br` no https://registro.br.
   O `.adv.br` e restrito a advogados/sociedades e exige validacao junto a OAB
   (vao pedir o numero da OAB). Por isso o numero da OAB precisa estar em maos.
2. No painel de DNS do Registro.br, criar um registro `A` apontando para o IP
   do seu VPS. Opcional: `www` como `A`/`CNAME` para o mesmo destino.
3. A propagacao do DNS pode levar de minutos a algumas horas.

---

## 1. Criar o site no aaPanel
- `Website` -> `Add site` -> dominio `raphaelsouzaadvocacia.adv.br`
  (adicione tambem `www.raphaelsouzaadvocacia.adv.br`).
- Tipo: estatico / PHP puro (nao usamos PHP). Isso cria a pasta
  `/www/raphaelsouzaadvocacia.adv.br` e o server block do nginx.
- Pode apagar o `index.html` de exemplo que o aaPanel criar.

---

## 2. Enviar o codigo
Opcao A - File Manager (mais simples): suba o `raphaelsouzaadvocacia-deploy.zip`
para a pasta do site e extraia ali.

Opcao B - git: se voce usar repositorio, faca `git clone` dentro da pasta.

Confira que ficaram la: `app.py`, `wsgi.py`, `gunicorn.conf.py`,
`requirements.txt`, `templates/`, `static/`, `deploy/`, `.env.example`.

NAO suba o `.env` nem o `leads.db` - eles sao criados no servidor (passos
abaixo). O `.env` guarda segredos e o banco guarda leads reais.

---

## 3. Criar o venv e instalar as dependencias
No Terminal do aaPanel (ou via SSH):

    cd /www/raphaelsouzaadvocacia.adv.br
    python3 -m venv venv
    source venv/bin/activate
    pip install --upgrade pip
    pip install -r requirements.txt

O `venv` fica dentro da pasta do site, entao entra no backup automatico.

---

## 4. Criar o .env de producao
Crie `/www/raphaelsouzaadvocacia.adv.br/.env`
(File Manager -> novo arquivo, ou `nano .env`). Modelo:

    SECRET_KEY=<gere um novo, veja abaixo>
    ADMIN_USER=admin
    ADMIN_PASSWORD_HASH='<gere o hash de uma senha forte, veja abaixo>'
    SESSION_COOKIE_SECURE=1

    SITE_DOMAIN=https://raphaelsouzaadvocacia.adv.br
    SITE_BRAND=Raphael Souza Advocacia
    SITE_LAWYER=Raphael Souza
    SITE_OAB=OAB/UF 000.000
    SITE_CNPJ=27.594.182/0001-22
    SITE_CITY=<cidade/UF>
    SITE_WHATSAPP=55DDDNUMERO
    SITE_EMAIL=contato@raphaelsouzaadvocacia.adv.br
    SITE_PHONE=(DD) 99999-9999
    SITE_TIKTOK=https://www.tiktok.com/@raphael.souza.advocacia
    SITE_YOUTUBE=https://www.youtube.com/@raphael.souza.advocacia
    SITE_LINKEDIN=https://linkedin.com/in/raphael-souza-advocacia

Gerar um `SECRET_KEY` novo:

    venv/bin/python -c "import secrets; print(secrets.token_hex(32))"

Gerar o hash da senha do admin (mantenha entre aspas simples no `.env`, porque
o hash contem o caractere `$`):

    venv/bin/python -c "from werkzeug.security import generate_password_hash as g; print(g('SUA_SENHA_FORTE'))"

Proteger o arquivo:

    chmod 600 .env
    chown www:www .env

---

## 5. Servico systemd (gunicorn)
O modelo esta em `deploy/raphaelsouzaadvocacia.service`. Instale:

    cp deploy/raphaelsouzaadvocacia.service /etc/systemd/system/raphaelsouzaadvocacia.service
    systemctl daemon-reload
    systemctl enable --now raphaelsouzaadvocacia
    systemctl status raphaelsouzaadvocacia

Confira o usuario dono da pasta (`ls -ld /www/wwwroot`). Se nao for `www`,
ajuste `User`/`Group` no `.service`.

Teste local no servidor:

    curl -I http://127.0.0.1:8000

Deve responder `200` ou `302`. Logs ao vivo:

    journalctl -u raphaelsouzaadvocacia -f

Backup do servico: o arquivo em `/etc/systemd/system` NAO fica em `/www/wwwroot`.
A copia fonte-da-verdade esta em `deploy/` (dentro da pasta do site), que entra
no backup. Se preferir que o proprio aaPanel gerencie o daemon (e o inclua no
backup dele), use o `Python Project Manager` ou o `Supervisor` do App Store
apontando para o mesmo comando:
`venv/bin/gunicorn --config gunicorn.conf.py wsgi:application`.

---

## 6. Proxy reverso no nginx (aaPanel)
Edite a configuracao do site (`Site` -> `Configuracao`) e cole os blocos de
`deploy/nginx-proxy.conf` DENTRO do bloco `server { ... }`. Alternativa: usar a
tela `Proxy reverso` do aaPanel apontando para `http://127.0.0.1:8000` e
acrescentar apenas o bloco `location /static/`.

Salve (o aaPanel recarrega o nginx). Teste:

    curl -I http://raphaelsouzaadvocacia.adv.br

---

## 7. SSL (HTTPS)
- `aaPanel` -> `Site` -> `SSL` -> `Let's Encrypt`. Requer DNS ja apontado e as
  portas 80/443 abertas (em `Seguranca` do aaPanel E no firewall do provedor).
- Ative `Force HTTPS`.
- Com o HTTPS funcionando, confirme `SESSION_COOKIE_SECURE=1` no `.env` e
  reinicie: `systemctl restart raphaelsouzaadvocacia`.

---

## 8. Testes finais
- `https://raphaelsouzaadvocacia.adv.br` - home, paginas internas, rodape.
- `/sitemap.xml` e `/robots.txt` respondendo.
- Enviar um lead de teste pelo formulario e ver em `/admin/leads`.
- Fazer login no `/admin/login` com a senha forte e apagar o lead de teste.
- Google Search Console: cadastrar o dominio e enviar o sitemap.

---

## 9. Backup (o que voce pediu)
- `aaPanel` -> `Backup` / tarefa agendada: incluir a pasta do site
  `/www/raphaelsouzaadvocacia.adv.br`. Isso leva codigo + `venv` +
  `leads.db` + `deploy/raphaelsouzaadvocacia.service` + `deploy/nginx-proxy.conf`.
- Como o banco e um SQLite dentro da pasta, o backup do site ja leva os leads.
  Para backup "a quente" 100% seguro, da para rodar um `.backup` do sqlite antes;
  para o volume de um site de leads, o backup normal da pasta ja atende.

---

## Checklist antes de divulgar
- [ ] Senha do admin forte (nao a senha de teste)
- [ ] SECRET_KEY novo e unico no servidor
- [ ] SESSION_COOKIE_SECURE=1 com HTTPS ativo
- [ ] Dados reais preenchidos: OAB, WhatsApp, e-mail, cidade
- [ ] Pagina de Politica de Privacidade (LGPD)
- [ ] Revisao do texto conforme a OAB (Provimento 205/2021: tom sobrio, sem
      promessa de resultado nem captacao indevida)

---

## Atualizacoes futuras
Para publicar uma mudanca: suba os arquivos alterados e, se mexeu em `.py`:

    systemctl restart raphaelsouzaadvocacia

Mudancas apenas em `templates/` ou `static/` nao exigem restart.
