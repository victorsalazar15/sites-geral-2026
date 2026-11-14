# Controle Parental — Proxy de filtragem via terminal

Este projeto gera um instalador único (`Instalar.bat`) que, executado com
permissão de administrador no notebook do seu filho, instala um **proxy local
que intercepta o tráfego HTTPS dos navegadores** (Chrome, Edge e Firefox) e
bloqueia/redireciona sites de acordo com regras que **você controla pelo
mesmo backend Django do app Android de controle parental**
(`App_de_controle_parental/backend`, modelos `SiteRule`/`GlobalSiteRule`).

O notebook do filho passa a se comportar como "mais um aparelho" registrado
nesse backend — o proxy busca `GET /api/rules/` periodicamente e aplica.

## Por que um proxy, e não uma extensão de navegador

A primeira versão deste projeto tentava forçar a instalação de uma extensão
via política de registro (`ExtensionInstallForcelist`). Chrome e Edge
bloqueiam isso deliberadamente em PCs não matriculados numa gestão
corporativa (mensagem em `edge://policy`: *"Este dispositivo não é gerenciado
por sua organização"*) — e publicar a extensão numa loja pública não era
opção. O proxy resolve isso porque:

- Funciona nos três navegadores sem depender de nenhuma política específica
  de extensão (só a política comum de proxy, que não tem essa trava).
- Bloqueia/redireciona por **domínio inteiro OU por página específica**
  (URL completa) — DNS sozinho não enxerga o caminho da URL, só o domínio.
- Redireciona de verdade (ex: abre `google.com`/`bing.com` no lugar do site
  bloqueado), não só derruba a conexão.

**Importante — leia antes de instalar:** o proxy intercepta HTTPS instalando
um certificado raiz confiável no Windows (só dentro dos 3 navegadores, não na
máquina inteira — outros apps não são afetados). Se a conta do seu filho no
Windows for administrador, ele consegue *encontrar e remover* esse
certificado/serviço manualmente (`certmgr.msc`, `services.msc`) — não existe
proteção client-side que resista a quem tem admin na própria máquina. A
defesa real é a conta dele ser **padrão, sem admin**.

## Como funciona

- **Motor**: [`mitmproxy`](https://mitmproxy.org) (`mitmdump`), rodando como
  serviço do Windows via [NSSM](https://nssm.cc) — inicia sozinho no boot,
  reinicia sozinho se cair.
- **Login**: o `Instalar.bat` mostra uma tela de login/cadastro na hora de
  instalar (mesma conta do app — `POST /api/auth/login/` ou
  `/api/auth/register/`). O token obtido ali fica guardado em
  `tokens.json`; a senha não é salva em nenhum arquivo.
- **Regras**: `proxy\addon.py` usa esse token pra buscar
  `GET /api/rules/?device_identifier=...` a cada 60s (configurável), renovando
  o token sozinho quando expira (dura ~10 anos, então login manual de novo é
  raríssimo). Se a VPS cair, mantém a última lista boa conhecida (não libera
  tudo, não derruba a internet).
- **Certificado**: gerado pelo próprio `mitmdump` no primeiro start, instalado
  no repositório Trusted Root do Windows (`certutil`) e confiado
  automaticamente pelo Firefox via política `ImportEnterpriseRoots`.
- **Escopo**: só Chrome/Edge/Firefox são configurados para passar pelo proxy
  (política `ProxySettings` no Chrome/Edge, bloco `Proxy` no Firefox) — não
  mexe no proxy do Windows inteiro, então não quebra Windows Update, apps de
  loja, apps bancários etc.

## Passo 1 — Baixe as ferramentas de terceiros (uma vez só)

Coloque em `build\tools\`:
- `mitmproxy-<versão>-windows-x86_64.zip` — [mitmproxy.org/downloads](https://mitmproxy.org/downloads/)
- `nssm-2.24.zip` — [nssm.cc/download](https://nssm.cc/download)

## Passo 2 — Empacote o proxy (no seu próprio PC, como você mesmo)

```powershell
powershell -ExecutionPolicy Bypass -File build\Prepare-Proxy.ps1
```

Isso extrai `mitmdump.exe` + `nssm.exe`, junta com `proxy\addon.py`, e gera
`dist\proxy-payload.zip` / `dist\proxy\`.

## Passo 3 — Gere o instalador para o notebook do seu filho

```powershell
powershell -ExecutionPolicy Bypass -File build\Build-Installer.ps1 -ApiBase "https://sua-vps.com"
```

Só precisa da URL do backend — **não leva e-mail/senha aqui**. Isso gera
`saida\Instalar.bat` + `saida\Install-ProxyFilter.ps1` + `saida\payload\`
(mitmdump/nssm/addon). Copie a pasta `saida\` inteira.

## Passo 4 — Leve `saida\` até o computador do seu filho

Pendrive, OneDrive, como preferir. No notebook dele:

1. Duplo clique em `Instalar.bat`.
2. UAC pede confirmação — clique **Sim**.
3. Aparece uma telinha de **login/cadastro** — a mesma conta do app
   (e-mail/senha). Se a conta já existe, clique "Entrar"; se não, "Criar
   conta nova". A senha nunca é salva em disco — só o token de acesso fica
   guardado, do mesmo jeito que o app faz.
4. Pronto — instala o serviço, o certificado, e configura os 3 navegadores
   silenciosamente. Log em `C:\ProgramData\ParentalControl\install.log`.

Como o cadastro é o mesmo `/api/auth/register/` do app, as regras globais
(`GlobalSiteRule`, cadastradas no painel administrativo) já aplicam
automaticamente pra essa conta nova assim que ela é criada.

## Gerenciando as regras depois

Não precisa reinstalar nada no notebook do filho: as regras vêm do backend
Django (mesmo painel/admin usado pelo app Android — `GlobalSiteRule` aplica a
todo aparelho, `SiteRule` é por aparelho). O proxy busca a lista nova sozinho
a cada 60s.

## Removendo tudo

Rode como administrador no notebook do seu filho:

```powershell
powershell -ExecutionPolicy Bypass -File deploy\Uninstall-ParentalControl.ps1
```

Isso para/remove o serviço, remove o certificado do Trusted Root, e reverte
as políticas de proxy dos 3 navegadores.
