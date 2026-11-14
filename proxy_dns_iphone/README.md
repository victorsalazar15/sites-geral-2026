# Controle Parental via DNS (iPhone)

Sistema proprio de filtragem de conteudo por DNS, sem depender de roteador nem
de apps de terceiros. Bloqueia/redireciona por **dominio inteiro** ou por
**URL especifica** (ex.: `pornhub.com/brasileiras`), inclusive em HTTPS.

## Status: Fase 1 + 2 concluidas (nucleo + persistencia), com o proxy MITM
seletivo (originalmente Fase 5/6) trazido para agora, porque redirecionamento
por URL especifica em HTTPS exige essa peca desde o inicio.

## Integracao com o backend existente (Controle Parental / Android)

Este projeto **nao usa mais banco de dados proprio para dispositivos e
regras**. Passou a ler direto do banco do backend Django que ja existe em
`Controle parental terminal ADM/backend` -- o mesmo banco que o app Android
usa (`db/django_source.py`, tabelas `core_childdevice`/`core_siterule`, so
leitura). Cadastro de conta e regras agora acontece no painel novo desse
backend (`/iphone/`), nao mais pela CLI daqui.

- Cada iPhone vira um `ChildDevice` normal la, com `device_identifier` no
  formato `iphone-<token>` (constante `DJANGO_IPHONE_PREFIX` em `config.py`,
  precisa bater com `IPHONE_PREFIX` em `core/iphone_views.py` do backend).
- `db/database.py` (schema proprio, `data/parental.db`) continua existindo
  só para o **log de consultas** (`query_log`) -- isso nao foi movido pro
  Django. As funcoes de device/rule/category desse arquivo e os comandos
  `device`/`rule`/`category` da CLI (`cli/manage.py`) ficaram **legado**: nao
  afetam mais o que e de fato aplicado nas consultas DNS.
- **Limitacao ainda aberta**: os proxies HTTP/TLS (porta 80/443) ainda nao
  sabem identificar de qual iPhone veio a conexao (chegam sem token nenhum),
  entao hoje sempre chamam `decide_full(..., device_token=None)`, que nunca
  bate regra nenhuma (sem token = sem regra, decisao cai em "allow"). Isso so
  vai funcionar de ponta a ponta quando o roteamento por dispositivo da Fase
  4/5 existir (token no path do DoH, ou IP dedicado por aparelho no proxy --
  ver secao mais abaixo). O servidor DNS puro (porta 53) ja aceita um
  `device_token` como parametro, so falta alguém preenchê-lo.
- Se o backend um dia migrar de SQLite para Postgres (`DB_ENGINE=postgres`),
  `db/django_source.py` precisa trocar de `aiosqlite` para uma conexao
  Postgres (ex.: `asyncpg`) -- hoje só funciona lendo o arquivo `db.sqlite3`
  diretamente.

O que **ja funciona e foi testado**:
- Servidor DNS assincrono (UDP+TCP) com motor de decisao proprio (nada de
  Pi-hole/AdGuard).
- Bloqueio/permissao/redirecionamento por dominio, com heranca automatica de
  subdominios (`pornhub.com` cobre `www.pornhub.com`, `cdn.pornhub.com`, etc.).
- Categorias (grupos de dominios ligados/desligados em bloco).
- Regras por dispositivo (override de uma regra global).
- **Redirecionamento real por URL especifica** (`/brasileiras`), em HTTP e em
  HTTPS -- nao e um bloqueio disfarcado, e um `302 Found` de verdade para o
  destino configurado.
- Banco SQLite com log completo de cada consulta (dominio, path, decisao,
  tempo de resposta).
- CLI de administracao (`cli/manage.py`) para cadastrar dispositivos, regras,
  categorias e consultar logs -- substituto temporario do painel web.

O que **ainda falta** (proximas fases):
- Fase 3: expor o proprio endpoint DoH (`/dns-query`) atras de TLS publico
  (Let's Encrypt) para o iPhone conseguir usar DNS criptografado.
- Fase 4: gerador de perfil `.mobileconfig` assinado (DNS + confianca na CA
  propria) e identificacao de dispositivo via token na URL DoH.
- Fase 5: no de borda nos EUA com cache, repassando para a VPS da Malasia.
- Fase 6: API REST (FastAPI) + painel web substituindo a CLI.

## Como funciona (visao rapida)

```
iPhone consulta um dominio
        |
        v
Servidor DNS (dns_engine/) -- decide com base nas regras do banco:
  - ALLOW    -> repassa pro upstream (1.1.1.1) e devolve a resposta real
  - BLOCK    -> NXDOMAIN (dominio sem regra por URL)
  - INSPECT  -> devolve o IP do proxy (dominio tem redirect ou regra por URL,
                so da pra decidir depois de ver o path)
        |
        v
Proxy HTTP (porta 80) ou Proxy TLS (porta 443, MITM SO nesses dominios)
  le Host + path de verdade e decide:
  - block    -> pagina de aviso
  - redirect -> 302 Found pro destino configurado (dominio ou URL especifica)
  - allow    -> reconecta de verdade no backend real e repassa os bytes
```

O proxy TLS so recebe trafego dos dominios que o DNS mandou pra ele -- ou
seja, so existe MITM para os dominios que voce colocou nas regras. Todo o
resto do trafego HTTPS do aparelho (banco, WhatsApp, App Store...) nunca
passa perto do proxy.

## Instalar dependencias

```bash
pip install -r requirements.txt
```

## Gerar a CA propria (uma vez so)

A chave privada gerada aqui e o segredo mais sensivel do sistema -- so deve
existir na VPS, nunca no git (ja esta no `.gitignore`).

```bash
python -m ca.generate_root_ca
```

## Rodar tudo junto (dev local)

Por padrao usa portas altas pra nao exigir root/administrador e nao colidir
com servicos locais (mDNS na 5353, Apache/XAMPP na 8080):
DNS na `15353`, HTTP na `18080`, TLS na `8443`. Em producao (VPS Linux),
sobrescreva via variaveis de ambiente para as portas reais (53/80/443, que
exigem root).

```bash
python main.py
```

## Cadastrar dispositivo e regras (agora no backend Django)

Cadastro de conta, iPhone e regras de redirecionamento acontece no painel
novo do backend, nao mais por aqui:

```
http://<host-do-backend>/iphone/cadastro/   -- criar conta + primeiro iPhone
http://<host-do-backend>/iphone/            -- painel (depois de logado)
```

A CLI deste projeto (`cli/manage.py`) ainda existe, mas so os comandos
`logs` continuam relevantes (consultam o log local de consultas DNS/proxy):

```bash
python -m cli.manage logs --limit 20
```

Os comandos `device`/`rule`/`category` da CLI escrevem no banco local antigo
(`data/parental.db`), que **nao e mais consultado** pelo motor de decisao --
use o painel `/iphone/` do backend para isso.

## Testar sem iPhone (dig/curl equivalentes)

Windows nao tem `dig` nem `nslookup` com porta customizada facilmente, entao
os scripts de teste em `tests/` fazem isso em Python puro:

```bash
python tests/dns_client_test.py          # consultas DNS cruas
python tests/tls_client_test.py          # HTTPS validando contra a CA propria
curl -H "Host: bet365.com" http://127.0.0.1:18080/
```

## Pontos de atencao ja tratados no codigo

- **Subdominios**: bloqueio/redirecionamento em `dominio.com` cobre qualquer
  subdominio automaticamente (`dns_engine/resolver.py`).
- **AAAA/HTTPS/SVCB**: quando o dominio esta bloqueado ou em inspecao, esses
  tipos de registro voltam vazios (NOERROR sem resposta) para nao abrir uma
  rota alternativa que contorne o filtro.
- **TTL do cache de regras**: o servidor recarrega as regras do banco a cada
  5s (`RULES_RELOAD_INTERVAL`), entao uma mudanca no painel/CLI demora no
  maximo esse tempo pra valer.
- **Certificado por dominio**: gerado sob demanda na primeira conexao,
  cacheado em disco (`ca/generated/leaf_cache/`), assinado pela CA propria.

## O que ainda precisa de decisao/trabalho antes de ir pro iPhone de verdade

1. **Fallback aberto vs fechado**: hoje, se o upstream (1.1.1.1) nao
   responder, a consulta cai em SERVFAIL (efetivamente "fechado" -- nada
   abre). Confirmar se e esse o comportamento desejado.
2. **Identificacao por dispositivo via DoH**: o mecanismo de token por URL
   (`/dns-query/<token>`) ainda nao existe -- por enquanto so regras globais
   valem sobre UDP/TCP puro. Alem disso, como o proxy HTTP/TLS recebe
   conexoes sem o token (o iPhone so manda a conexao crua pro IP), regras
   *por dispositivo* em dominios com regra de URL vao precisar de um IP (ou
   IP:porta) dedicado por dispositivo no proxy -- este e o proximo problema
   de design a resolver na Fase 4/5.
3. **iCloud Private Relay** precisa ficar desativado no iPhone (ou o perfil
   precisa forcar isso), senao ele contorna o filtro.
