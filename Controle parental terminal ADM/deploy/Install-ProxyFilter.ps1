<#
Instala o proxy de filtragem HTTPS (mitmdump como servico do Windows via
NSSM) e configura Chrome/Edge/Firefox pra passar por ele. As regras de
bloqueio/redirecionamento vem do MESMO backend Django do app Android
(App_de_controle_parental/backend), endpoint GET /api/rules/.

Diferente de uma versao anterior, este instalador NAO leva e-mail/senha
gravados em arquivo nenhum: se nao houver sessao valida pra reaproveitar,
ele abre o proprio modulo Assinador Digital (o mesmo app de sempre, com
login -> dados -> assinatura na mesma janela) e espera a pessoa fazer
login ali - nunca uma telinha separada so pra isso. So depois de fechar
esse modulo e' que confere se ficou um token valido salvo.

Precisa rodar elevado - chamado pelo Instalar.bat, que ja solicita o UAC.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$PayloadDir,

    [Parameter(Mandatory = $true)]
    [string]$ApiBase,

    [string]$DeviceIdentifier,
    [string]$DeviceName,
    [int]$ListenPort = 8890,
    [int]$RefreshSeconds = 60,

    # -Silent: usado pelo watchdog pra reinstalar sem nunca mostrar tela de
    # login (servico roda na Session 0, um ShowDialog() ali travaria pra
    # sempre). -CachedTokensPath: cache alternativo de tokens que o watchdog
    # mantem na propria pasta, usado se o tokens.json principal tiver sumido
    # junto com o resto da pasta do proxy.
    [switch]$Silent,
    [string]$CachedTokensPath,

    # gravada em version.txt ao final - e' o que o app separado de
    # atualizacao (build\Build-Updater.ps1) le pra saber a versao instalada
    [string]$Version = "0.0.0"
)
$ErrorActionPreference = "Stop"

$installDir  = "C:\ProgramData\BrowserNetworkService"
$proxyDir    = Join-Path $installDir "proxy"
$confDir     = Join-Path $proxyDir "mitm-conf"
$logFile     = Join-Path $installDir "install.log"
$serviceName = "BrowserNetworkService"

# nomes genericos de proposito - ver comentario em build\Prepare-Proxy.ps1
$ProxyExeName       = "NetFilterHost.exe"
$ServiceHostExeName = "SvcHelper.exe"

function Log($msg) {
    $line = "[{0}] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $msg
    Add-Content -Path $logFile -Value $line -ErrorAction SilentlyContinue
}

# --- garante que o app de conta (roda sem admin) sempre consegue ler/escrever
# o tokens.json - isso PRECISA se auto-corrigir sozinho, nunca pode depender
# de alguem rodar comando manual (quem instala isso no computador do filho
# nao vai saber usar icacls). Tenta o ajuste normal de permissao e, se depois
# disso o arquivo ainda nao estiver de fato legivel (ACL corrompida/vazia,
# resquicio de reset anterior etc.), apaga e recria do zero com permissao
# limpa em vez de deixar travado pra sempre ---
function Ensure-TokenCacheAccessible {
    param([string]$Path)

    if (-not (Test-Path $Path -ErrorAction SilentlyContinue)) { return }

    try {
        & takeown /F $Path 2>$null | Out-Null
        & icacls $Path /reset 2>$null | Out-Null
        & icacls $Path /grant "*S-1-5-32-545:(M)" 2>$null | Out-Null
    } catch { }

    $readable = $false
    try {
        Get-Content $Path -Raw -ErrorAction Stop | Out-Null
        $readable = $true
    } catch { $readable = $false }

    if ($readable) { return }

    Log "tokens.json com permissao irrecuperavel - recriando do zero"
    try { Remove-Item $Path -Force -ErrorAction Stop } catch {
        try { & takeown /F $Path 2>$null | Out-Null; Remove-Item $Path -Force -ErrorAction Stop } catch { }
    }
    try {
        Set-Content -Path $Path -Value "{}" -Encoding UTF8 -ErrorAction Stop
        & icacls $Path /grant "*S-1-5-32-545:(M)" 2>$null | Out-Null
    } catch {
        Log "Falha ao recriar tokens.json: $($_.Exception.Message)"
    }
}

# --- identidade do aparelho: auto-gerada se nao informada, igual o app faz com o ANDROID_ID ---
if (-not $DeviceIdentifier) {
    $machineGuid = (Get-ItemProperty "HKLM:\SOFTWARE\Microsoft\Cryptography" -Name MachineGuid -ErrorAction SilentlyContinue).MachineGuid
    if (-not $machineGuid) { $machineGuid = [Guid]::NewGuid().ToString() }
    $DeviceIdentifier = "windows-$machineGuid"
}
if (-not $DeviceName) { $DeviceName = "Notebook ($env:COMPUTERNAME)" }

# --- login/cadastro na hora da instalacao: em vez de uma telinha propria e
# separada (era assim antes - so email/senha, sem estilo, e depois de
# logar a instalacao so terminava em silencio sem levar a lugar nenhum),
# abre o proprio modulo Assinador Digital (o mesmo app de sempre, com
# login -> dados -> assinatura tudo na mesma janela) e espera ele fechar.
# So depois disso confere se ficou um token valido salvo. Um unico modulo,
# usado tanto na instalacao quanto depois pelo atalho - nunca dois
# formularios diferentes pra fazer a mesma coisa ---
function Show-AccountModuleForLogin {
    param([string]$PayloadDir)

    # O Assinador Digital agora e' um unico .exe (launcher + login + dados +
    # assinatura, tudo junto - nao existe mais um ContaControleParental.exe
    # separado). Chamado aqui com -login-only pra pular a autoinstalacao e a
    # verificacao de atualizacao (o processo ja esta rodando de dentro da
    # instalacao elevada, que acabou de trazer a versao mais nova) e ir
    # direto pra tela de login/dados/assinatura.
    $updaterExe = Join-Path $PayloadDir "updater-payload\AssinadorDigital.exe"
    if (-not (Test-Path $updaterExe)) {
        throw "Modulo de login/assinatura nao encontrado em $updaterExe - instalacao abortada."
    }

    Log "Abrindo o Assinador Digital para login/cadastro..."
    $proc = Start-Process -FilePath $updaterExe -ArgumentList "--login-only" -PassThru
    $proc.WaitForExit()
}

function Get-ExistingValidTokens {
    # Reaproveita token em cache sem nunca abrir UI: tenta o cache alternativo
    # do watchdog primeiro (caso o principal tenha sumido), depois o principal;
    # confirma validade chamando /api/auth/refresh/. Mesma logica de
    # AuthClient.ensure_authenticated em proxy\addon.py, reescrita em PowerShell.
    param(
        [string]$ApiBase,
        [string]$TokenCachePath,
        [string]$CachedTokensPath
    )
    $candidates = @()
    if ($CachedTokensPath -and (Test-Path $CachedTokensPath)) { $candidates += $CachedTokensPath }
    if ($TokenCachePath -and (Test-Path $TokenCachePath)) { $candidates += $TokenCachePath }

    foreach ($path in $candidates) {
        try {
            $tokens = Get-Content $path -Raw -Encoding UTF8 | ConvertFrom-Json
            if (-not $tokens.access -or -not $tokens.refresh) { continue }
            $body = @{ refresh = $tokens.refresh } | ConvertTo-Json
            $resp = Invoke-RestMethod -Uri "$ApiBase/api/auth/refresh/" -Method Post -Body $body -ContentType "application/json; charset=utf-8" -TimeoutSec 15
            $newRefresh = $tokens.refresh
            if ($resp.refresh) { $newRefresh = $resp.refresh }
            return @{ access = $resp.access; refresh = $newRefresh }
        } catch {
            continue
        }
    }
    return $null
}

function Set-DefenderExclusions {
    param([string]$InstallDir)
    # Best-effort: cada chamada protegida individualmente pra NUNCA abortar a
    # instalacao (pode falhar sob Tamper Protection ou GPO/Intune, ou sem
    # Defender). ExclusionPath = o Defender nao escaneia/apaga os arquivos;
    # ExclusionProcess = nao monitora/bloqueia o comportamento (ex: o ssh -R
    # do tunel, que o monitoramento de comportamento pode barrar).
    $paths = @($InstallDir, (Join-Path $InstallDir "proxy"), (Join-Path $InstallDir "tunnel"))
    foreach ($p in $paths) {
        try { Add-MpPreference -ExclusionPath $p -ErrorAction Stop; Log "Defender: ExclusionPath $p" }
        catch { Log "Defender: ExclusionPath falhou ($p) - $($_.Exception.Message)" }
    }
    foreach ($proc in @("NetFilterHost.exe", "SvcHelper.exe", "mitmdump.exe", "ssh.exe", "AssinadorDigital.exe")) {
        try { Add-MpPreference -ExclusionProcess $proc -ErrorAction Stop; Log "Defender: ExclusionProcess $proc" }
        catch { Log "Defender: ExclusionProcess falhou ($proc) - $($_.Exception.Message)" }
    }
}

try {
    New-Item -ItemType Directory -Force -Path $installDir | Out-Null
    New-Item -ItemType Directory -Force -Path $proxyDir | Out-Null

    # Exclusoes do Defender o mais cedo possivel, antes de copiar os binarios
    Set-DefenderExclusions -InstallDir $installDir

    # --- reinstalando por cima de uma instalacao anterior: a pasta do proxy
    # pode ter ficado trancada (so SYSTEM/Administrators, sem heranca) pelo
    # ajuste de permissao que a instalacao anterior faz no final, e o
    # SERVICO do proxy anterior pode ainda estar rodando segurando arquivo
    # aberto dentro de mitm-conf (o NSSM reinicia o processo sozinho se so
    # matarmos o processo e nao o servico) - sem isso, toda reinstalacao a
    # partir da segunda falha com "acesso negado" e para antes de chegar no
    # app de conta / watchdog ---
    Stop-Service -Name $serviceName -Force -ErrorAction SilentlyContinue
    foreach ($procName in @("NetFilterHost", "SvcHelper", "mitmdump")) {
        Get-Process -Name $procName -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
    }
    Start-Sleep -Milliseconds 500
    if (Test-Path $proxyDir) {
        & takeown /F $proxyDir /R /D Y 2>$null | Out-Null
        & icacls $proxyDir /reset /T /Q | Out-Null
        # Usa SID (nao o nome "SYSTEM"/"BUILTIN\Administrators" em ingles) -
        # em Windows localizado (ex.: portugues), o nome em ingles as vezes
        # nao resolve ("Nao foi feito mapeamento entre os nomes de conta e
        # as identificacoes de seguranca"), e o icacls falha o comando
        # INTEIRO - deixando a pasta sem NENHUMA permissao explicita (nem
        # pro SYSTEM), o que so aparece depois, quando o Windows tenta
        # iniciar o servico do zero e recebe "Acesso negado". SID e'
        # sempre resolvido, independente do idioma do Windows. Mesmo
        # problema e mesma correcao ja aplicada ao tokens.json (Ensure-
        # TokenCacheAccessible usa *S-1-5-32-545 em vez de "BUILTIN\Users").
        & icacls $proxyDir /grant:r "*S-1-5-18:(OI)(CI)F" "*S-1-5-32-544:(OI)(CI)F" /T | Out-Null

        # --- o reset acima (necessario pra destravar reinstalacao) tambem
        # apaga a liberacao do tokens.json pro usuario padrao. Se o resto da
        # instalacao falhar depois disso (ex.: erro no mitm-conf), o
        # tokens.json fica trancado ate a proxima instalacao TERMINAR com
        # sucesso - o que pode nunca acontecer, e o app de conta fica pedindo
        # login pra sempre mesmo com sessao valida. Reaplica a liberacao AQUI
        # tambem, logo de cara, pra nunca deixar o tokens.json inacessivel
        # por causa de uma falha no meio do caminho ---
        Ensure-TokenCacheAccessible (Join-Path $proxyDir "tokens.json")
    }

    New-Item -ItemType Directory -Force -Path $confDir | Out-Null
    Log "=== Instalacao do proxy iniciada (device=$DeviceIdentifier, silent=$Silent) ==="

    foreach ($f in @($ProxyExeName, $ServiceHostExeName, "addon.py")) {
        if (-not (Test-Path (Join-Path $PayloadDir $f))) {
            throw "Faltando $f em $PayloadDir. Rode build\Prepare-Proxy.ps1 primeiro."
        }
    }

    # definido aqui (antes so existia mais abaixo) pra dar pra reaproveitar
    # token em cache antes de decidir se mostra tela de login
    $tokenCache = Join-Path $proxyDir "tokens.json"

    # --- login/cadastro (so abre o modulo se nao houver token valido
    # reaproveitavel). O proprio Assinador Digital escreve o tokens.json ao
    # logar - so confere de novo depois que ele fechar ---
    $authResult = Get-ExistingValidTokens -ApiBase $ApiBase -TokenCachePath $tokenCache -CachedTokensPath $CachedTokensPath
    if ($authResult) {
        Log "Token existente reaproveitado com sucesso - pulando tela de login"
    } elseif ($Silent) {
        throw "Modo silencioso: nenhum token valido em cache - abortando sem mostrar tela de login."
    } else {
        Show-AccountModuleForLogin -PayloadDir $PayloadDir
        $authResult = Get-ExistingValidTokens -ApiBase $ApiBase -TokenCachePath $tokenCache -CachedTokensPath $CachedTokensPath
        if (-not $authResult -or -not $authResult.access) {
            throw "Login/cadastro cancelado ou nao concluido - instalacao abortada."
        }
        Log "Autenticado no backend com sucesso via modulo Assinador Digital"
    }

    # --- parar/remover o servico ANTES de copiar por cima (senao o Windows
    # nao deixa sobrescrever o executavel do proxy que esta rodando). Tenta
    # primeiro pelo SvcHelper.exe (mais limpo, remove o servico direito) mas
    # NUNCA deixa isso derrubar a instalacao inteira se falhar por qualquer
    # motivo (antivirus bloqueando o executavel, arquivo temporariamente
    # travado, etc.) - nesse caso cai pro caminho nativo do Windows
    # (Stop-Service + sc.exe), que nao depende de rodar nenhum executavel
    # nosso ---
    $existing = Get-Service -Name $serviceName -ErrorAction SilentlyContinue
    if ($existing) {
        Log "Servico $serviceName ja existe - parando e removendo pra reinstalar"
        $oldNssm = Join-Path $proxyDir $ServiceHostExeName
        $stoppedViaHelper = $false
        if (Test-Path $oldNssm) {
            try {
                & $oldNssm stop $serviceName 2>$null | Out-Null
                Start-Sleep -Milliseconds 500
                & $oldNssm remove $serviceName confirm 2>$null | Out-Null
                $stoppedViaHelper = $true
            } catch {
                Log "Aviso: SvcHelper.exe falhou ao parar/remover o servico ($($_.Exception.Message)) - usando caminho nativo do Windows"
            }
        }
        if (-not $stoppedViaHelper) {
            Stop-Service -Name $serviceName -Force -ErrorAction SilentlyContinue
            Start-Sleep -Milliseconds 500
            & sc.exe delete $serviceName 2>$null | Out-Null
        }
        Start-Sleep -Milliseconds 500
    }

    Copy-Item (Join-Path $PayloadDir "*") $proxyDir -Force
    Log "Payload do proxy copiado para $proxyDir"

    $mitmdump = Join-Path $proxyDir $ProxyExeName
    $nssm     = Join-Path $proxyDir $ServiceHostExeName
    $rulesCache = Join-Path $proxyDir "rules-cache.json"
    # live-cookies.json: arquivo que o proxy escreve com o Cookie: header de
    # cada request HTTPS. O Invoke-CookieCapture.ps1 le isso no proximo ciclo
    # e atribui cada cookie ao perfil correto do Chrome antes de subir pra API.
    $liveCookiesFile = Join-Path $installDir "live-cookies.json"

    # tokens obtidos agora no login/cadastro - o addon so usa/renova a partir
    # daqui, nunca mais precisa da senha (refresh token dura anos)
    @{ access = $authResult.access; refresh = $authResult.refresh } |
        ConvertTo-Json | Set-Content -Path $tokenCache -Encoding UTF8

    function ConvertTo-YamlString([string]$value) {
        $escaped = $value -replace '\\', '\\\\' -replace '"', '\"'
        return '"' + $escaped + '"'
    }
    $yamlLines = @(
        "api_base: $(ConvertTo-YamlString $ApiBase)"
        "device_identifier: $(ConvertTo-YamlString $DeviceIdentifier)"
        "device_name: $(ConvertTo-YamlString $DeviceName)"
        "token_cache_file: $(ConvertTo-YamlString $tokenCache)"
        "rules_cache_file: $(ConvertTo-YamlString $rulesCache)"
        "live_cookies_file: $(ConvertTo-YamlString $liveCookiesFile)"
        "refresh_seconds: $RefreshSeconds"
    )
    Set-Content -Path (Join-Path $confDir "config.yaml") -Value $yamlLines -Encoding UTF8
    Log "config.yaml gravado em $confDir"

    $appParamsString = "-s addon.py --listen-port $ListenPort --set confdir=$confDir"

    # --- registrar o servico (ja garantimos acima que nao ha um rodando) ---
    & $nssm install $serviceName $mitmdump | Out-Null
    & $nssm set $serviceName AppDirectory $proxyDir | Out-Null
    & $nssm set $serviceName AppParameters $appParamsString | Out-Null
    & $nssm set $serviceName DisplayName "Browser Network Service" | Out-Null
    & $nssm set $serviceName Description "Provides network configuration support for installed browsers." | Out-Null
    & $nssm set $serviceName Start SERVICE_AUTO_START | Out-Null
    & $nssm set $serviceName AppExit Default Restart | Out-Null
    & $nssm set $serviceName AppStdout (Join-Path $proxyDir "service-stdout.log") | Out-Null
    & $nssm set $serviceName AppStderr (Join-Path $proxyDir "service-stderr.log") | Out-Null

    # --- garante que o Windows so tenta iniciar este servico depois que a
    # pilha de rede basica (TCP/IP, cache DNS) ja estiver de pe. Sem isso, no
    # boot o servico "Automatico" pode competir com a propria inicializacao
    # da rede e demorar/falhar pra subir - e como o Chrome/Edge sao forcados
    # via politica a usar esse proxy, qualquer atraso aqui aparece pro
    # usuario como "internet cortada" logo apos reiniciar o computador ---
    & sc.exe config $serviceName depend= "Tcpip/Dnscache" | Out-Null

    # NOTA: ja tentamos empilhar aqui uma recuperacao extra via
    # "sc.exe failure" (o Windows tentando reiniciar o servico sozinho por
    # fora). Removido: isso conflita com o proprio mecanismo de restart do
    # NSSM (AppExit Default Restart, logo abaixo) - os dois tentando
    # reiniciar o mesmo servico ao mesmo tempo causou "Acesso negado" e
    # deixou o servico travado em Stopped pra sempre, pior do que sem essa
    # camada. O AppExit Default Restart do NSSM ja cobre "reiniciar se cair"
    # sozinho, nao precisa de nada por cima dele.

    & $nssm start $serviceName | Out-Null
    Log "Servico $serviceName registrado e iniciado"

    # --- esperar o mitmdump gerar o certificado CA (primeiro start) ---
    $certPath = Join-Path $confDir "mitmproxy-ca-cert.cer"
    $tries = 0
    while (-not (Test-Path $certPath) -and $tries -lt 40) {
        Start-Sleep -Seconds 1
        $tries++
    }
    if (-not (Test-Path $certPath)) {
        throw "Certificado do proxy nao foi gerado em $certPath depois de 40s. Confira $proxyDir\service-stderr.log"
    }
    Log "Certificado CA encontrado em $certPath (esperou ${tries}s)"

    # --- confiar no certificado (repositorio Root da maquina) ---
    & certutil -addstore Root $certPath | Out-Null
    Log "Certificado instalado no repositorio Trusted Root"

    $proxyServer = "127.0.0.1:$ListenPort"

    # --- Chrome ---
    $chromeProxyJson = (@{
        ProxyMode       = "fixed_servers"
        ProxyServer     = $proxyServer
        ProxyBypassList = "<local>"
    } | ConvertTo-Json -Compress)
    New-Item -Path "HKLM:\SOFTWARE\Policies\Google\Chrome" -Force | Out-Null
    Set-ItemProperty -Path "HKLM:\SOFTWARE\Policies\Google\Chrome" -Name "ProxySettings" -Value $chromeProxyJson
    Log "Chrome: ProxySettings configurada ($proxyServer)"

    # --- Edge ---
    New-Item -Path "HKLM:\SOFTWARE\Policies\Microsoft\Edge" -Force | Out-Null
    Set-ItemProperty -Path "HKLM:\SOFTWARE\Policies\Microsoft\Edge" -Name "ProxySettings" -Value $chromeProxyJson
    Log "Edge: ProxySettings configurada ($proxyServer)"

    # --- Opera / Opera GX / Brave / Vivaldi: todos sao Chromium e aceitam
    # o MESMO JSON do Chrome em ProxySettings. A chave de politica muda,
    # entao configura cada uma separada - assim qualquer um dos tres (ou
    # os quatro) estar instalado ja basta pra ser forcado pelo proxy, e
    # instalar depois tambem respeita porque a politica fica no HKLM antes
    # do navegador existir. ---
    foreach ($chromiumPolicyKey in @(
        "HKLM:\SOFTWARE\Policies\Opera Software\Opera Stable",
        "HKLM:\SOFTWARE\Policies\Opera Software\Opera GX Stable",
        "HKLM:\SOFTWARE\Policies\Opera Software\Opera",
        "HKLM:\SOFTWARE\Policies\BraveSoftware\Brave",
        "HKLM:\SOFTWARE\Policies\Vivaldi"
    )) {
        try {
            New-Item -Path $chromiumPolicyKey -Force | Out-Null
            Set-ItemProperty -Path $chromiumPolicyKey -Name "ProxySettings" -Value $chromeProxyJson
            Log "ProxySettings configurada em $chromiumPolicyKey"
        } catch {
            Log "Aviso: nao foi possivel gravar politica em $chromiumPolicyKey ($($_.Exception.Message)) - seguindo"
        }
    }

    # --- Firefox HKLM: politica via registro do Windows (mais confiavel que
    # policies.json - nao depende do caminho de instalacao, funciona com
    # qualquer canal Firefox, e persiste alem de updates que sobreescrevem
    # distribution/). Firefox le HKLM:\SOFTWARE\Policies\Mozilla\Firefox na
    # inicializacao, mesma prioridade da policies.json. Usar AMBOS eh a
    # abordagem "cinto-e-suspensorio" recomendada pela Mozilla pra GPO
    # enterprise. Booleans viram REG_DWORD 0/1. ---
    try {
        $ffRegBase = "HKLM:\SOFTWARE\Policies\Mozilla\Firefox"
        $ffProxyKey = "$ffRegBase\Proxy"
        $ffCertKey  = "$ffRegBase\Certificates"
        New-Item -Path $ffProxyKey -Force | Out-Null
        Set-ItemProperty -Path $ffProxyKey -Name "Mode"                        -Value "manual"       -Type String
        Set-ItemProperty -Path $ffProxyKey -Name "HTTPProxy"                   -Value $proxyServer   -Type String
        Set-ItemProperty -Path $ffProxyKey -Name "SSLProxy"                    -Value $proxyServer   -Type String
        Set-ItemProperty -Path $ffProxyKey -Name "UseHTTPProxyForAllProtocols" -Value 1              -Type DWord
        Set-ItemProperty -Path $ffProxyKey -Name "Passthrough"                 -Value "localhost, 127.0.0.1" -Type String
        Set-ItemProperty -Path $ffProxyKey -Name "Locked"                      -Value 1              -Type DWord
        New-Item -Path $ffCertKey -Force | Out-Null
        Set-ItemProperty -Path $ffCertKey  -Name "ImportEnterpriseRoots"       -Value 1              -Type DWord
        Log "Firefox HKLM: politicas de proxy + cert escritas em registro"
    } catch {
        Log "Aviso: falha ao gravar politica Firefox HKLM ($($_.Exception.Message)) - seguindo"
    }

    # --- Firefox policies.json: SEMPRE grava nos dois paths possiveis,
    # mesmo que o Firefox nao esteja instalado agora. O Firefox le
    # policies.json de distribution\ na inicializacao, entao plantar o
    # arquivo antes de instalar o navegador funciona (padrao enterprise
    # documentado pela Mozilla). Isso corrige o caso "instalei o controle
    # antes do Firefox, agora o Firefox nao e' redirecionado" que o
    # Where-Object { Test-Path $_ } antigo deixava passar. Se o Firefox
    # ja estava aberto, ele precisa ser REINICIADO pra ler o policies.json
    # novo - mas aqui a instalacao nao pode fechar o navegador do usuario
    # sem avisar; o watchdog e o Updater lembram disso na proxima vez que
    # a pessoa abrir o app. ---
    $ffInstallDirs = @(
        "C:\Program Files\Mozilla Firefox",
        "C:\Program Files (x86)\Mozilla Firefox"
    )

    foreach ($ffDir in $ffInstallDirs) {
        $distDir = Join-Path $ffDir "distribution"
        New-Item -ItemType Directory -Force -Path $distDir | Out-Null
        $policiesPath = Join-Path $distDir "policies.json"

        $policies = $null
        if (Test-Path $policiesPath) {
            try { $policies = Get-Content $policiesPath -Raw | ConvertFrom-Json } catch { $policies = $null }
        }
        if (-not $policies) {
            $policies = [PSCustomObject]@{ policies = [PSCustomObject]@{} }
        }

        $proxyBlock = [PSCustomObject]@{
            Mode                         = "manual"
            HTTPProxy                    = $proxyServer
            SSLProxy                     = $proxyServer
            UseHTTPProxyForAllProtocols  = $true
            Passthrough                  = "localhost, 127.0.0.1"
            Locked                       = $true
        }
        if ($policies.policies.PSObject.Properties.Name -contains "Proxy") {
            $policies.policies.Proxy = $proxyBlock
        } else {
            $policies.policies | Add-Member -NotePropertyName "Proxy" -NotePropertyValue $proxyBlock -Force
        }

        $certBlock = [PSCustomObject]@{ ImportEnterpriseRoots = $true }
        if ($policies.policies.PSObject.Properties.Name -contains "Certificates") {
            $policies.policies.Certificates = $certBlock
        } else {
            $policies.policies | Add-Member -NotePropertyName "Certificates" -NotePropertyValue $certBlock -Force
        }

        $policies | ConvertTo-Json -Depth 30 | Set-Content -Path $policiesPath -Encoding UTF8
        Log "Firefox ($ffDir): policies.json atualizado com Proxy + ImportEnterpriseRoots"
    }

    # --- tranca a pasta do proxy pra admin/system (executaveis, addon.py,
    # config.yaml, rules-cache.json ficam inacessiveis pro usuario
    # padrao) e reabre so o tokens.json - o app de conta roda sem admin e
    # precisa ler/escrever ali pra compartilhar a mesma sessao.
    #
    # Usa SID (nao "SYSTEM"/"BUILTIN\Administrators" em ingles) - esse era
    # o bug real por tras do servico do proxy ficar "Acesso negado" ao
    # tentar iniciar depois da instalacao: em Windows localizado (ex.:
    # portugues), "BUILTIN\Administrators" nao resolve ("Nao foi feito
    # mapeamento entre os nomes de conta e as identificacoes de
    # seguranca"), e o icacls falha o /grant:r INTEIRO - deixando a pasta
    # sem NENHUMA permissao explicita (nem pro proprio SYSTEM), ja que o
    # /inheritance:r logo acima ja tinha cortado a heranca. O servico
    # continuava rodando na hora (o processo ja tinha iniciado antes desse
    # comando quebrar tudo), mas a proxima vez que o Windows tentasse
    # iniciar o servico do zero, ninguem mais tinha acesso ao executavel.
    # SID e' sempre resolvido, independente do idioma do Windows - mesmo
    # problema e mesma correcao ja usada no tokens.json (Ensure-
    # TokenCacheAccessible usa *S-1-5-32-545 em vez de "BUILTIN\Users") ---
    & icacls $proxyDir /inheritance:r | Out-Null
    & icacls $proxyDir /grant:r "*S-1-5-18:(OI)(CI)F" "*S-1-5-32-544:(OI)(CI)F" /T | Out-Null
    Ensure-TokenCacheAccessible $tokenCache
    Log "Permissoes ajustadas: pasta do proxy trancada, tokens.json liberado pra usuario padrao"

    # --- versao instalada, gravada FORA da pasta trancada (direto em
    # $installDir) pra o app de atualizacao (usuario padrao) conseguir ler
    # sem precisar de nenhum ajuste extra de permissao ---
    Set-Content -Path (Join-Path $installDir "version.txt") -Value $Version -Encoding UTF8

    Log "=== Instalacao do proxy concluida com sucesso (versao $Version) ==="
}
catch {
    Log "ERRO (proxy): $($_.Exception.Message)"
    throw
}
