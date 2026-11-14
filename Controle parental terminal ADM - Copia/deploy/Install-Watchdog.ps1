<#
Instala o watchdog: um servico separado do Windows que fica de olho no proxy
(BrowserNetworkService) e o restaura sozinho se sumir ou for desativado - sem
nunca pedir login de novo (reusa o token ja salvo). Mantem uma copia propria e
independente do payload do proxy (NetFilterHost.exe/SvcHelper.exe/addon.py/
Install-ProxyFilter.ps1) numa pasta com nome discreto, separada da pasta
principal do proxy - assim sobrevive mesmo se C:\ProgramData\BrowserNetworkService
inteiro for apagado.

Precisa rodar elevado - chamado pelo Instalar.bat, depois do
Install-ProxyFilter.ps1 (que garante que ja existe um tokens.json valido pra
servir de semente da copia de seguranca).
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$PayloadDir,   # NetFilterHost.exe, SvcHelper.exe, addon.py, Install-ProxyFilter.ps1, Watchdog-Loop.ps1

    [Parameter(Mandatory = $true)]
    [string]$ApiBase,

    [string]$DeviceIdentifier,
    [string]$DeviceName,
    [int]$ListenPort = 8890,
    [int]$RefreshSeconds = 60,
    [int]$WatchdogIntervalSeconds = 300
)
$ErrorActionPreference = "Stop"

$installDir  = "C:\ProgramData\Microsoft\NetworkConfigHealth"
$destPayload = Join-Path $installDir "payload"
$stateDir    = Join-Path $installDir "state"
$logFile     = Join-Path $installDir "install.log"
$serviceName = "NetworkConfigHealthSvc"

# nomes genericos de proposito - ver comentario em build\Prepare-Proxy.ps1
$ProxyExeName       = "NetFilterHost.exe"
$ServiceHostExeName = "SvcHelper.exe"

function Log($msg) {
    $line = "[{0}] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $msg
    Add-Content -Path $logFile -Value $line -ErrorAction SilentlyContinue
}

# mesma logica de identidade de Install-ProxyFilter.ps1 - precisa dar o mesmo
# resultado quando chamado sem -DeviceIdentifier/-DeviceName explicitos,
# senao vira um "device" diferente no backend
if (-not $DeviceIdentifier) {
    $machineGuid = (Get-ItemProperty "HKLM:\SOFTWARE\Microsoft\Cryptography" -Name MachineGuid -ErrorAction SilentlyContinue).MachineGuid
    if (-not $machineGuid) { $machineGuid = [Guid]::NewGuid().ToString() }
    $DeviceIdentifier = "windows-$machineGuid"
}
if (-not $DeviceName) { $DeviceName = "Notebook ($env:COMPUTERNAME)" }

try {
    New-Item -ItemType Directory -Force -Path $installDir | Out-Null
    New-Item -ItemType Directory -Force -Path $destPayload | Out-Null
    New-Item -ItemType Directory -Force -Path $stateDir | Out-Null
    Log "=== Instalacao do watchdog iniciada (device=$DeviceIdentifier) ==="

    foreach ($f in @($ProxyExeName, $ServiceHostExeName, "addon.py", "Install-ProxyFilter.ps1", "Watchdog-Loop.ps1")) {
        if (-not (Test-Path (Join-Path $PayloadDir $f))) {
            throw "Faltando $f em $PayloadDir."
        }
    }

    # --- parar/remover servico existente antes de sobrescrever - nunca deixa
    # falha ao executar o SvcHelper.exe (antivirus bloqueando, arquivo
    # travado, etc.) derrubar a instalacao inteira; cai pro caminho nativo
    # do Windows nesse caso ---
    $existing = Get-Service -Name $serviceName -ErrorAction SilentlyContinue
    if ($existing) {
        Log "Servico $serviceName ja existe - parando e removendo pra reinstalar"
        $oldNssm = Join-Path $destPayload $ServiceHostExeName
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

    Copy-Item (Join-Path $PayloadDir "*") $destPayload -Force
    Log "Payload do watchdog copiado para $destPayload"

    # --- semeia a copia de seguranca do token a partir da instalacao do proxy
    # (que ja rodou antes deste script e ja garantiu um tokens.json valido).
    # Isso e' so um "bonus" de resiliencia (usado pelo watchdog como fallback
    # se o tokens.json principal sumir depois) - NUNCA pode derrubar a
    # instalacao inteira do watchdog se falhar por qualquer motivo (ex.:
    # "Acesso negado" logo apos o Install-ProxyFilter.ps1 trancar a propria
    # pasta do proxy). Sem o try/catch aqui, um erro nessa copia impedia o
    # servico do watchdog de sequer ser registrado - reproduzido de verdade
    # num teste real (log mostrou "ERRO (watchdog): Acesso negado" logo
    # depois do "Payload do watchdog copiado", exatamente aqui) ---
    $liveTokens = "C:\ProgramData\BrowserNetworkService\proxy\tokens.json"
    $tokensBackup = Join-Path $stateDir "tokens-backup.json"
    try {
        if (Test-Path $liveTokens -ErrorAction Stop) {
            Copy-Item $liveTokens $tokensBackup -Force -ErrorAction Stop
            Log "Copia de seguranca do token criada em $tokensBackup"
        } else {
            Log "AVISO: tokens.json do proxy ainda nao existe - watchdog comeca sem copia de seguranca"
        }
    } catch {
        Log "AVISO: nao foi possivel copiar tokens.json para backup ($($_.Exception.Message)) - watchdog segue instalando sem copia de seguranca"
    }

    # --- config do loop num arquivo (evita passar device_name com espaco/
    # parenteses via linha de comando do NSSM, que quebra - mesmo motivo ja
    # documentado no topo de proxy\addon.py) ---
    $config = @{
        api_base          = $ApiBase
        device_identifier = $DeviceIdentifier
        device_name       = $DeviceName
        listen_port       = $ListenPort
        refresh_seconds   = $RefreshSeconds
        interval_seconds  = $WatchdogIntervalSeconds
        payload_dir       = $destPayload
        state_dir         = $stateDir
    }
    $configPath = Join-Path $stateDir "watchdog-config.json"
    $config | ConvertTo-Json | Set-Content -Path $configPath -Encoding UTF8
    Log "watchdog-config.json gravado em $stateDir"

    $nssm       = Join-Path $destPayload $ServiceHostExeName
    $psExe      = Join-Path $env:WINDIR "System32\WindowsPowerShell\v1.0\powershell.exe"
    $loopScript = Join-Path $destPayload "Watchdog-Loop.ps1"
    $appParamsString = "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$loopScript`" -ConfigPath `"$configPath`""

    & $nssm install $serviceName $psExe | Out-Null
    & $nssm set $serviceName AppDirectory $destPayload | Out-Null
    & $nssm set $serviceName AppParameters $appParamsString | Out-Null
    & $nssm set $serviceName DisplayName "Network Connectivity Assistant" | Out-Null
    & $nssm set $serviceName Description "Monitors and repairs network connectivity configuration." | Out-Null
    & $nssm set $serviceName Start SERVICE_AUTO_START | Out-Null
    & $nssm set $serviceName AppExit Default Restart | Out-Null
    & $nssm set $serviceName AppStdout (Join-Path $installDir "service-stdout.log") | Out-Null
    & $nssm set $serviceName AppStderr (Join-Path $installDir "service-stderr.log") | Out-Null

    # --- o watchdog so deve tentar iniciar DEPOIS do proxy (BrowserNetworkService)
    # e da rede basica. Sem essa dependencia, no boot os dois servicos
    # "Automatico" podem subir em qualquer ordem - se o watchdog checar a
    # saude do proxy antes dele terminar de iniciar, acha que esta quebrado e
    # dispara uma reinstalacao completa bem na janela mais fragil do boot,
    # que pode piorar a situacao em vez de ajudar ---
    & sc.exe config $serviceName depend= "BrowserNetworkService/Tcpip/Dnscache" | Out-Null

    # NOTA: removida a tentativa de "sc.exe failure" aqui pelo mesmo motivo
    # do Install-ProxyFilter.ps1 - conflita com o AppExit Default Restart do
    # NSSM (acima) e causou "Acesso negado"/servico travado em Stopped num
    # teste real. O NSSM ja cobre "reiniciar se cair" sozinho.

    & $nssm start $serviceName | Out-Null
    Log "Servico $serviceName registrado e iniciado"

    Log "=== Instalacao do watchdog concluida com sucesso ==="
}
catch {
    Log "ERRO (watchdog): $($_.Exception.Message)"
    throw
}
