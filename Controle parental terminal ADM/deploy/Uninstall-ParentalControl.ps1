<#
Remove o proxy de filtragem (servico, certificado, politicas de proxy do
Chrome/Edge/Firefox) e apaga os arquivos em C:\ProgramData\BrowserNetworkService.
Tambem limpa resquicios de nomes usados em versoes anteriores deste projeto
(ParentalControl / ParentalControlProxy / SecuritySystemHost), caso a maquina
tenha sido usada nos testes anteriores.
Rode como administrador.
#>
$ErrorActionPreference = "Stop"

# nome atual + nomes antigos (versoes anteriores deste projeto), pra limpar
# tudo mesmo que a maquina tenha resquicio de testes com nome diferente
$installDirs  = @(
    "C:\ProgramData\BrowserNetworkService",
    "C:\ProgramData\SecuritySystemHost",
    "C:\ProgramData\ParentalControl",
    "C:\ProgramData\Microsoft\NetworkConfigHealth"
)
$serviceNames = @("BrowserNetworkService", "SecuritySystemHost", "ParentalControlProxy", "NetworkConfigHealthSvc", "NetworkTunnelService")

function Log($msg) {
    Write-Host $msg
}

# --- mata primeiro qualquer processo relacionado (proxy E watchdog) -
# antes mesmo de mexer nos servicos. O watchdog roda com "reiniciar
# sozinho se cair", entao so remover o registro do servico nao basta se o
# processo em si ainda estiver de pe por um instante - ele podia rodar mais
# um ciclo de "cura" bem na hora que estamos desinstalando e reinstalar
# tudo de volta silenciosamente, dando a impressao de que nada foi limpo ---
function Stop-RelatedProcesses {
    Get-Process -Name "SvcHelper", "NetFilterHost", "mitmdump", "nssm" -ErrorAction SilentlyContinue |
        Stop-Process -Force -ErrorAction SilentlyContinue
    # o loop do watchdog roda como powershell.exe com Watchdog-Loop.ps1 nos
    # argumentos - mata especificamente esse, sem matar powershell de outra
    # coisa que porventura esteja aberta
    Get-CimInstance Win32_Process -Filter "Name = 'powershell.exe'" -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -match "Watchdog-Loop\.ps1" } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
}
Stop-RelatedProcesses

# --- parar/remover o(s) servico(s) do proxy ---
foreach ($serviceName in $serviceNames) {
    $svc = Get-Service -Name $serviceName -ErrorAction SilentlyContinue
    if (-not $svc) { continue }
    # busca recursiva por qualquer um dos nomes usados pelo nssm.exe ao longo
    # do projeto (SvcHelper.exe = nome atual, generico de proposito; nssm.exe
    # = nome original, caso a maquina tenha resquicio de uma instalacao mais
    # antiga) - o proxy guarda em <dir>\proxy\, o watchdog em <dir>\payload\
    $foundNssm = $installDirs |
        ForEach-Object { Get-ChildItem -Path $_ -Include "SvcHelper.exe", "nssm.exe" -Recurse -ErrorAction SilentlyContinue } |
        Select-Object -First 1 -ExpandProperty FullName
    $stoppedViaHelper = $false
    if ($foundNssm) {
        try {
            & $foundNssm stop $serviceName 2>$null | Out-Null
            Start-Sleep -Milliseconds 500
            & $foundNssm remove $serviceName confirm 2>$null | Out-Null
            $stoppedViaHelper = $true
        } catch {
            Log "Aviso: $foundNssm falhou ao parar/remover $serviceName ($($_.Exception.Message)) - usando caminho nativo do Windows"
        }
    }
    if (-not $stoppedViaHelper) {
        Stop-Service -Name $serviceName -Force -ErrorAction SilentlyContinue
        Start-Sleep -Milliseconds 500
        & sc.exe delete $serviceName 2>$null | Out-Null
    }

    # confere de verdade que sumiu - se o SCM ainda mostrar o servico
    # (delete as vezes fica "pendente" ate todos os handles fecharem),
    # forca de novo antes de seguir
    Start-Sleep -Milliseconds 500
    if (Get-Service -Name $serviceName -ErrorAction SilentlyContinue) {
        Stop-Service -Name $serviceName -Force -ErrorAction SilentlyContinue
        & sc.exe delete $serviceName 2>$null | Out-Null
        Start-Sleep -Milliseconds 500
    }
    Log "Servico $serviceName removido"
}

# mais uma vez depois de mexer nos servicos, garantindo que nao sobrou
# nenhum processo de pe antes de chegar na parte que apaga as pastas
Stop-RelatedProcesses

# --- remover o certificado CA do proxy do repositorio Trusted Root. O
# provider Cert:\ do PowerShell pode lancar uma excecao .NET "crua" (ex.:
# "Acesso negado") que IGNORA o -ErrorAction SilentlyContinue do cmdlet -
# sem o try/catch aqui, isso derrubava o script inteiro nesse ponto e tudo
# depois (politicas de proxy, AssinadorDigital, perfis de usuario, backup de
# tokens/assinaturas) nunca era executado ---
$mitmCerts = Get-ChildItem Cert:\LocalMachine\Root -ErrorAction SilentlyContinue |
    Where-Object { $_.Subject -match "mitmproxy" }
foreach ($c in $mitmCerts) {
    try {
        Remove-Item "Cert:\LocalMachine\Root\$($c.Thumbprint)" -Force -ErrorAction Stop
        Log "Certificado removido do Trusted Root: $($c.Subject)"
    } catch {
        Log "Aviso: nao foi possivel remover certificado $($c.Subject) ($($_.Exception.Message)) - seguindo com o resto da desinstalacao"
    }
}

# --- Chrome / Edge / Opera / Opera GX / Brave / Vivaldi: remover ProxySettings ---
foreach ($key in @(
    "HKLM:\SOFTWARE\Policies\Google\Chrome",
    "HKLM:\SOFTWARE\Policies\Microsoft\Edge",
    "HKLM:\SOFTWARE\Policies\Opera Software\Opera Stable",
    "HKLM:\SOFTWARE\Policies\Opera Software\Opera GX Stable",
    "HKLM:\SOFTWARE\Policies\Opera Software\Opera",
    "HKLM:\SOFTWARE\Policies\BraveSoftware\Brave",
    "HKLM:\SOFTWARE\Policies\Vivaldi"
)) {
    if (Test-Path $key) {
        Remove-ItemProperty -Path $key -Name "ProxySettings" -ErrorAction SilentlyContinue
    }
}
Log "Chrome/Edge/Opera/Brave/Vivaldi: ProxySettings removida"

# --- Firefox HKLM: remover politicas de proxy, certificado e extensao do registro ---
foreach ($ffRegKey in @(
    "HKLM:\SOFTWARE\Policies\Mozilla\Firefox\Proxy",
    "HKLM:\SOFTWARE\Policies\Mozilla\Firefox\Certificates"
)) {
    if (Test-Path $ffRegKey) {
        Remove-Item $ffRegKey -Recurse -Force -ErrorAction SilentlyContinue
    }
}
Log "Firefox HKLM: politicas de proxy/cert removidas do registro"

# --- resquicio do mecanismo antigo (extensao forcada), se existir ---
foreach ($key in @(
    "HKLM:\SOFTWARE\Policies\Google\Chrome\ExtensionInstallForcelist",
    "HKLM:\SOFTWARE\Policies\Microsoft\Edge\ExtensionInstallForcelist"
)) {
    if (Test-Path $key) {
        Remove-Item $key -Recurse -Force
        Log "Removido resquicio antigo: $key"
    }
}

# --- Firefox: remover Proxy / Certificates / ExtensionSettings do policies.json.
# Nao filtra com Test-Path no diretorio do Firefox: o instalador agora planta
# o policies.json mesmo sem o Firefox instalado (caso "Firefox foi instalado
# depois do controle parental"), entao o uninstaller tambem precisa achar o
# arquivo mesmo quando o diretorio Mozilla Firefox foi criado so pelo
# instalador. So pula se o policies.json em si nao existe (bloco abaixo). ---
$ffInstallDirs = @(
    "C:\Program Files\Mozilla Firefox",
    "C:\Program Files (x86)\Mozilla Firefox"
)

foreach ($ffDir in $ffInstallDirs) {
    $policiesPath = Join-Path $ffDir "distribution\policies.json"
    if (-not (Test-Path $policiesPath)) { continue }
    try {
        $policies = Get-Content $policiesPath -Raw | ConvertFrom-Json
    } catch { continue }

    foreach ($section in @("Proxy", "Certificates", "ExtensionSettings")) {
        if ($policies.policies.PSObject.Properties.Name -contains $section) {
            $policies.policies.PSObject.Properties.Remove($section)
        }
    }

    if (@($policies.policies.PSObject.Properties).Count -eq 0) {
        Remove-Item $policiesPath -Force
        Log "Firefox ($ffDir): policies.json removido (estava vazio)"
    } else {
        $policies | ConvertTo-Json -Depth 30 | Set-Content -Path $policiesPath -Encoding UTF8
        Log "Firefox ($ffDir): politicas removidas de policies.json"
    }
}

# --- residuo de versoes antigas (antes do Assinador Digital virar um unico
# .exe): pasta do antigo app de conta separado (ContaControleParental.exe)
# em Program Files e sua entrada no Painel de Controle. So existe em
# maquinas que ainda nao passaram por uma atualizacao completa ---
$accountAppDir = "C:\Program Files\ContaControleParental"
$oldAccountAppShortcut = Join-Path $env:ProgramData "Microsoft\Windows\Start Menu\Programs\Controle Parental.lnk"
$accountAppUninstallKey = "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\ContaControleParental"

Remove-Item $oldAccountAppShortcut -Force -ErrorAction SilentlyContinue
Remove-Item $accountAppUninstallKey -Recurse -Force -ErrorAction SilentlyContinue
if (Test-Path $accountAppDir) {
    Remove-Item $accountAppDir -Recurse -Force -ErrorAction SilentlyContinue
    Log "Removido: $accountAppDir"
}

# --- Assinador Digital (launcher/updater): pasta propria em Program Files,
# atalhos na Area de Trabalho e no Menu Iniciar (todos os usuarios), e
# entrada no Painel de Controle ---
$updaterDir = "C:\Program Files\AssinadorDigital"
$updaterDesktopShortcut = Join-Path $env:Public "Desktop\Assinador Digital.lnk"
$updaterStartMenuShortcut = Join-Path $env:ProgramData "Microsoft\Windows\Start Menu\Programs\Assinador Digital.lnk"
$updaterUninstallKey = "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\AssinadorDigital"

Remove-Item $updaterDesktopShortcut -Force -ErrorAction SilentlyContinue
Remove-Item $updaterStartMenuShortcut -Force -ErrorAction SilentlyContinue
Remove-Item $updaterUninstallKey -Recurse -Force -ErrorAction SilentlyContinue
if (Test-Path $updaterDir) {
    Remove-Item $updaterDir -Recurse -Force -ErrorAction SilentlyContinue
    Log "Removido: $updaterDir"
}

# --- copia por-usuario que o proprio AssinadorDigital.exe cria quando roda
# direto de um download avulso (fora da instalacao completa), + o pacote
# grande que ele baixa pra %TEMP% (ver Program.cs/DownloadAndInstall do
# Build-Updater.ps1). Isso fica na pasta de QUEM ABRIU O APP - normalmente
# a criança - que pode ser uma conta Windows diferente de quem roda este
# desinstalador (o responsavel, como admin). Sem isso, a copia e os
# atalhos na conta da criança sobrevivem a uma "desinstalacao completa" e
# da a impressao de que nada foi limpo. Por isso percorre TODOS os perfis
# de usuario da maquina, nao so o de quem esta rodando o script agora ---
$userProfileDirs = Get-ChildItem "C:\Users" -Directory -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -notin @("Public", "Default", "Default User", "All Users") } |
    Select-Object -ExpandProperty FullName

foreach ($profileDir in $userProfileDirs) {
    $userLocalCopyDir = Join-Path $profileDir "AppData\Local\AssinadorDigital"
    $userDesktopShortcut = Join-Path $profileDir "Desktop\Assinador Digital.lnk"
    $userStartMenuShortcut = Join-Path $profileDir "AppData\Roaming\Microsoft\Windows\Start Menu\Programs\Assinador Digital.lnk"
    $userDownloadTemp = Join-Path $profileDir "AppData\Local\Temp\AssinadorDigital-modulo-instalar.exe"

    if (Test-Path $userLocalCopyDir) {
        Remove-Item $userLocalCopyDir -Recurse -Force -ErrorAction SilentlyContinue
        Log "Removido: $userLocalCopyDir"
    }
    Remove-Item $userDesktopShortcut -Force -ErrorAction SilentlyContinue
    Remove-Item $userStartMenuShortcut -Force -ErrorAction SilentlyContinue
    Remove-Item $userDownloadTemp -Force -ErrorAction SilentlyContinue
    Remove-Item "$userDownloadTemp.part" -Force -ErrorAction SilentlyContinue
}

# --- preserva sessao (tokens.json) e historico de assinaturas antes de
# apagar tudo - mesmo numa desinstalacao completa, reinstalar depois nao deve
# pedir login de novo nem perder assinaturas ja feitas. Tudo aqui e' so um
# "bonus": se qualquer coisa der errado (ex.: permissao travada de um teste
# anterior), so pula o backup e segue pra desinstalacao normal - nunca deve
# travar/abortar a desinstalacao em si ---
$tokenCachePath = Join-Path $installDirs[0] "proxy\tokens.json"
$signaturesPath = Join-Path $installDirs[0] "signatures"

$tokenBackup = $null
try {
    if (Test-Path $tokenCachePath -ErrorAction SilentlyContinue) {
        $tokenBackup = Get-Content $tokenCachePath -Raw -ErrorAction Stop
    }
} catch {
    Log "Aviso: nao foi possivel fazer backup do tokens.json ($($_.Exception.Message)) - seguindo sem preservar sessao"
}

$sigBackupDir = $null
try {
    if (Test-Path $signaturesPath -ErrorAction SilentlyContinue) {
        $sigBackupDir = Join-Path $env:TEMP ("sig-backup-" + [Guid]::NewGuid().ToString("N"))
        Copy-Item $signaturesPath $sigBackupDir -Recurse -Force -ErrorAction Stop
    }
} catch {
    Log "Aviso: nao foi possivel fazer backup das assinaturas ($($_.Exception.Message)) - seguindo sem preservar"
    $sigBackupDir = $null
}

# --- apagar arquivos locais (removendo atributo oculto/sistema antes, senao
# alguns shells recusam). Se a pasta tiver ficado com permissao travada de
# algum teste anterior (ex.: reset de ACL que so liberou SYSTEM/Administrators
# sem heranca), toma posse antes de tentar apagar - e cada pasta e' isolada
# num try/catch pra uma falha aqui nao impedir de limpar o resto. Mata os
# processos relacionados mais uma vez logo antes - varias coisas rodaram
# entre a remocao dos servicos e aqui (certificado, politicas de
# navegador, apps), tempo suficiente pra algo reiniciar sozinho ---
Stop-RelatedProcesses
Start-Sleep -Milliseconds 300
foreach ($installDir in $installDirs) {
    if (Test-Path $installDir -ErrorAction SilentlyContinue) {
        try {
            & attrib.exe -h -s $installDir | Out-Null
            Remove-Item $installDir -Recurse -Force -ErrorAction Stop
            Log "Removido: $installDir"
        } catch {
            try {
                & takeown /F $installDir /R /D Y 2>$null | Out-Null
                & icacls $installDir /reset /T /Q | Out-Null
                Remove-Item $installDir -Recurse -Force -ErrorAction Stop
                Log "Removido (apos destravar permissao): $installDir"
            } catch {
                Log "ERRO ao remover $installDir mesmo apos destravar: $($_.Exception.Message)"
            }
        }
    }
}

# --- restaura sessao e assinaturas - a proxima instalacao encontra o token
# valido e nao mostra tela de login, e o historico de assinaturas continua ---
if ($tokenBackup) {
    $restoredProxyDir = Join-Path $installDirs[0] "proxy"
    New-Item -ItemType Directory -Force -Path $restoredProxyDir | Out-Null
    Set-Content -Path (Join-Path $restoredProxyDir "tokens.json") -Value $tokenBackup -Encoding UTF8
    Log "Sessao (tokens.json) preservada - proxima instalacao nao vai pedir login de novo"
}
if ($sigBackupDir) {
    $restoredSigDir = Join-Path $installDirs[0] "signatures"
    Copy-Item $sigBackupDir $restoredSigDir -Recurse -Force -ErrorAction SilentlyContinue
    Remove-Item $sigBackupDir -Recurse -Force -ErrorAction SilentlyContinue
    Log "Historico de assinaturas preservado"
}

# --- matar navegadores pra aplicar mudancas de politica imediatamente ---
Get-Process chrome,msedge,firefox,brave,opera -ErrorAction SilentlyContinue |
    Stop-Process -Force -ErrorAction SilentlyContinue

# --- forcar atualizacao de politicas de grupo ---
gpupdate /force /target:computer 2>$null | Out-Null

Log "Desinstalacao concluida."
