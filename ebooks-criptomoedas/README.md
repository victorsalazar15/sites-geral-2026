# Site juridico - Criptoativos (captura de leads)

Landing page profissional em Flask (Python) para um escritorio de advocacia
especializado em criptoativos. Varias paginas otimizadas para SEO, formulario
de contato com protecao anti-bot, armazenamento de leads em SQLite e painel
administrativo.

## Recursos

- Paginas de SEO: inicio, imposto de renda, heranca e sucessao, protecao
  patrimonial, defesa/recuperacao, sobre e contato.
- Schema JSON-LD (`LegalService`, `FAQPage`, `BreadcrumbList`), meta tags, Open
  Graph, `sitemap.xml` e `robots.txt` dinamicos, URLs canonicas e rodape com
  links internos para reforcar o SEO.
- Formulario de contato com nome, e-mail, WhatsApp, assunto e mensagem.
- Protecao anti-bot: honeypot, token assinado com trava de tempo, limite de
  envios por IP e validacao dos campos. Nao usa captcha externo.
- Banco SQLite (`leads.db`) e painel admin com login, filtros, busca, mudanca
  de status, exclusao e exportacao em CSV.
- Design escuro, responsivo e moderno, com texto sobrio adequado as regras de
  publicidade da OAB.

## Como rodar (local)

1. (Opcional) Crie um ambiente virtual:
   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   ```
2. Instale as dependencias:
   ```bash
   python -m pip install -r requirements.txt
   ```
3. Configure o ambiente. Copie `.env.example` para `.env` e preencha:
   - `SECRET_KEY`: gere com `python -c "import secrets; print(secrets.token_hex(32))"`
   - `ADMIN_PASSWORD_HASH`: gere com
     `python -c "from werkzeug.security import generate_password_hash as g; print(g('SUA_SENHA'))"`
   - Dados de contato e identidade do escritorio.
4. Rode:
   ```bash
   python app.py
   ```
5. Acesse `http://127.0.0.1:5000`. O painel fica em `http://127.0.0.1:5000/admin`.

Sem `.env`, o site roda em modo de desenvolvimento com admin `admin` / senha
`admin`. Defina credenciais reais antes de publicar.

## Onde ficam os leads

No arquivo `leads.db` (SQLite), na raiz do projeto. Ele contem dados pessoais
e **nao deve ser versionado** (ja esta no `.gitignore`). Faca backup com
cuidado e trate os dados conforme a LGPD.

## Publicacao (producao)

- Nao use o servidor de desenvolvimento do Flask em producao. Rode atras de um
  servidor WSGI (ex.: `gunicorn app:app` no Linux ou `waitress-serve` no
  Windows) e um proxy reverso com HTTPS.
- Defina `SECRET_KEY` e `ADMIN_PASSWORD_HASH` reais no ambiente.
- Ajuste `SITE_DOMAIN` para o dominio final (entra no sitemap e nas canonicas).
- Apos publicar, cadastre o `sitemap.xml` no Google Search Console.

## Avisos importantes

- **OAB:** a publicidade de advogados no Brasil segue o Codigo de Etica e o
  Provimento 205/2021. O texto foi mantido sobrio e informativo, mas o
  conteudo final deve ser revisado pelo advogado responsavel antes de ir ao ar.
- **LGPD:** o formulario coleta dados pessoais mediante consentimento. Mantenha
  uma Politica de Privacidade e trate os dados apenas para o contato.
- Preencha os campos de identidade (`SITE_BRAND`, `SITE_LAWYER`, `SITE_OAB`)
  com os dados reais do escritorio.
