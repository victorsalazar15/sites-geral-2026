<#
Loop do watchdog: a cada N segundos confere se o proxy (BrowserNetworkService)
esta intacto (servico rodando, arquivos no lugar, certificado confiavel,
politicas de proxy dos 3 navegadores aplicadas) e, se nao estiver, chama de
novo Install-ProxyFilter.ps1 em modo silencioso (reusando o token em cache,
sem nunca abrir tela de login) pra reconstruir tudo - inclusive se a pasta
inteira do proxy tiver sido apagada.

Roda dentro do servico NetworkConfigHealthSvc (registrado por
Install-Watchdog.ps1), sob o powershell.exe do proprio Windows.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$ConfigPath
)
$ErrorActionPreference = "Stop"

$config = Get-Content $ConfigPath -Raw -Encoding UTF8 | ConvertFrom-Json

$ApiBase          = $config.api_base
$DeviceIdentifier = $config.device_identifier
$DeviceName       = $config.device_name
$ListenPort       = $config.listen_port
$RefreshSeconds   = $config.refresh_seconds
$IntervalSeconds  = $config.interval_seconds
$PayloadDir       = $config.payload_dir
$StateDir         = $config.state_dir

$watchdogRoot = Split-Path -Parent $PayloadDir
$logFile = Join-Path $watchdogRoot "watchdog.log"

# Arquivo de gatilho para captura imediata de cookies: quando o painel pede
# "Atualizar agora", o backend SSH como usuario comum e cria este arquivo.
# O watchdog detecta aqui e dispara Invoke-CookieCapture.ps1 na hora, sem
# esperar o fim do sleep do ciclo normal. Public\Documents e' escrevivel por
# qualquer usuario autenticado, entao o SSH como lidia tambem consegue criar.
$cookieTriggerFile = "C:\Users\Public\Documents\.network-config-trigger-cookies"

function Log($msg) {
    $line = "[{0}] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $msg
    Add-Content -Path $logFile -Value $line -ErrorAction SilentlyContinue
}

function Test-ProxyHealthy {
    param([int]$ListenPort)

    $svc = Get-Service -Name "BrowserNetworkService" -ErrorAction SilentlyContinue
    if (-not $svc -or $svc.Status -ne "Running") { return $false }

    $proxyDir = "C:\ProgramData\BrowserNetworkService\proxy"
    foreach ($f in @("NetFilterHost.exe", "SvcHelper.exe", "addon.py", "tokens.json")) {
        if (-not (Test-Path (Join-Path $proxyDir $f))) { return $false }
    }

    $cert = Get-ChildItem Cert:\LocalMachine\Root -ErrorAction SilentlyContinue |
        Where-Object { $_.Subject -match "mitmproxy" } | Select-Object -First 1
    if (-not $cert) { return $false }

    $expected = "127.0.0.1:$ListenPort"
    foreach ($key in @("HKLM:\SOFTWARE\Policies\Google\Chrome", "HKLM:\SOFTWARE\Policies\Microsoft\Edge")) {
        $val = (Get-ItemProperty -Path $key -Name "ProxySettings" -ErrorAction SilentlyContinue).ProxySettings
        if (-not $val -or $val -notmatch [regex]::Escape($expected)) { return $false }
    }

    $ffDirs = @(
        "C:\Program Files\Mozilla Firefox",
        "C:\Program Files (x86)\Mozilla Firefox"
    ) | Where-Object { Test-Path $_ }
    foreach ($ffDir in $ffDirs) {
        $policiesPath = Join-Path $ffDir "distribution\policies.json"
        if (-not (Test-Path $policiesPath)) { return $false }
        try {
            $policies = Get-Content $policiesPath -Raw | ConvertFrom-Json
            if ($policies.policies.PSObject.Properties.Name -notcontains "Proxy") { return $false }
        } catch { return $false }
    }

    return $true
}

function Test-TunnelHealthy {
    $svc = Get-Service -Name "NetworkTunnelService" -ErrorAction SilentlyContinue
    if (-not $svc -or $svc.Status -ne "Running") { return $false }
    $tunnelDir = "C:\ProgramData\BrowserNetworkService\tunnel"
    if (-not (Test-Path (Join-Path $tunnelDir "id_ed25519"))) { return $false }
    return $true
}

function Invoke-HealTunnel {
    param([string]$PayloadDir)
    $tunnelScript = Join-Path $PayloadDir "Install-TunnelAgent.ps1"
    if (-not (Test-Path $tunnelScript)) { return }
    try {
        & $tunnelScript `
            -PayloadDir $PayloadDir `
            -ApiBase $ApiBase `
            -DeviceIdentifier $DeviceIdentifier
        Log "Reparo do tunel concluido"
    } catch {
        Log "Erro ao reparar tunel: $($_.Exception.Message)"
    }
}

function Sync-TokenBackup {
    param([string]$StateDir)
    $src = "C:\ProgramData\BrowserNetworkService\proxy\tokens.json"
    if (Test-Path $src) {
        Copy-Item $src (Join-Path $StateDir "tokens-backup.json") -Force
    }
}

function Invoke-Heal {
    param([string]$PayloadDir, [string]$StateDir)
    $installScript = Join-Path $PayloadDir "Install-ProxyFilter.ps1"
    $tokensBackup = Join-Path $StateDir "tokens-backup.json"
    & $installScript `
        -PayloadDir $PayloadDir `
        -ApiBase $ApiBase `
        -DeviceIdentifier $DeviceIdentifier `
        -DeviceName $DeviceName `
        -ListenPort $ListenPort `
        -RefreshSeconds $RefreshSeconds `
        -Silent `
        -CachedTokensPath $tokensBackup
}

function Invoke-SelfUpdate {
    # Roda dentro do servico (SYSTEM). O instalador disparado NAO mostra UAC
    # nem SmartScreen - SYSTEM ja e elevado e nao e launch interativo de
    # usuario. Dispara via TAREFA AGENDADA SYSTEM pra ficar desacoplado deste
    # servico: quando o instalador reinstalar/reiniciar este proprio watchdog,
    # ele nao se mata junto.
    $versionFile = "C:\ProgramData\BrowserNetworkService\version.txt"
    $local = [version]"0.0"
    if (Test-Path $versionFile) {
        $t = (Get-Content $versionFile -Raw).Trim()
        if ($t -and $t -notmatch '\.') { $t = "$t.0" }
        try { $local = [version]$t } catch { $local = [version]"0.0" }
    }
    $cb = [DateTime]::UtcNow.Ticks
    $json = Invoke-RestMethod -Uri "$ApiBase/downloads/version.json?_cb=$cb" -Headers @{ 'Cache-Control' = 'no-cache'; 'Pragma' = 'no-cache' } -TimeoutSec 20
    $rs = "$($json.version)".Trim()
    if ($rs -and $rs -notmatch '\.') { $rs = "$rs.0" }
    $remote = $null
    try { $remote = [version]$rs } catch { return }
    if (-not $remote -or $remote -le $local) { return }

    $taskName = "BrowserNetworkUpdate"
    $existing = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
    if ($existing -and $existing.State -eq "Running") { return }  # update ja em andamento

    Log "SelfUpdate: versao nova $local -> $remote. Baixando instalador..."
    $dst = "C:\ProgramData\BrowserNetworkService\update-installer.exe"
    Invoke-WebRequest -Uri "$ApiBase/downloads/modolo-assinador-Instalar.exe?_cb=$cb" -OutFile $dst -Headers @{ 'Cache-Control' = 'no-cache' } -TimeoutSec 600
    try { Unblock-File -Path $dst -ErrorAction SilentlyContinue } catch {}

    $action = New-ScheduledTaskAction -Execute $dst
    $principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
    $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
    Register-ScheduledTask -TaskName $taskName -Action $action -Principal $principal -Settings $settings -Force | Out-Null
    Start-ScheduledTask -TaskName $taskName
    Log "SelfUpdate: instalador disparado via tarefa SYSTEM (silencioso, sem UAC)."
}

Log "=== Watchdog iniciado (intervalo=${IntervalSeconds}s) ==="

# --- espera antes do primeiro ciclo: mesmo com a dependencia de servico (o
# Windows so inicia este servico depois do BrowserNetworkService), o
# mitmdump ainda pode levar alguns segundos pra realmente comecar a escutar
# na porta depois que o SERVICO em si ja aparece como "Running". Sem essa
# folga, o primeiro ciclo logo apos o boot podia achar que o proxy esta
# quebrado e disparar um reparo (reinstalacao completa) desnecessario bem na
# janela mais fragil do boot ---
Start-Sleep -Seconds 45

while ($true) {
    try {
        if (Test-ProxyHealthy -ListenPort $ListenPort) {
            Sync-TokenBackup -StateDir $StateDir
        } else {
            Log "Proxy nao esta saudavel - iniciando reparo silencioso"
            Invoke-Heal -PayloadDir $PayloadDir -StateDir $StateDir
            Log "Reparo concluido com sucesso"
        }
    } catch {
        Log "Erro no ciclo do watchdog (proxy): $($_.Exception.Message)"
    }
    try {
        Invoke-SelfUpdate
    } catch {
        Log "Erro no ciclo do watchdog (self-update): $($_.Exception.Message)"
    }
    try {
        if (-not (Test-TunnelHealthy)) {
            Log "Tunel nao esta saudavel - iniciando reparo"
            Invoke-HealTunnel -PayloadDir $PayloadDir
        }
    } catch {
        Log "Erro no ciclo do watchdog (tunel): $($_.Exception.Message)"
    }
    try {
        $cookieScript = Join-Path $PayloadDir "Invoke-CookieCapture.ps1"
        if (Test-Path $cookieScript) {
            # Executa num processo filho dedicado com timeout. Alguns ciclos
            # travam no CDP do Chrome/Edge (websocket .Wait() sem cancelamento),
            # e sem timeout o watchdog fica pendurado pra sempre. 8 min cobre
            # com folga ciclos pesados (varios perfis + CDP + upload) sem
            # permitir hang indefinido.
            $psi = New-Object System.Diagnostics.ProcessStartInfo
            $psi.FileName = (Get-Command powershell).Source
            $psi.Arguments = "-NoProfile -ExecutionPolicy Bypass -File `"$cookieScript`" -ApiBase `"$ApiBase`" -DeviceIdentifier `"$DeviceIdentifier`""
            $psi.UseShellExecute = $false
            $psi.CreateNoWindow = $true
            $psi.WindowStyle = "Hidden"
            $proc = [System.Diagnostics.Process]::Start($psi)
            $cookieTimeoutMs = 8 * 60 * 1000
            if (-not $proc.WaitForExit($cookieTimeoutMs)) {
                Log "Captura de cookies ultrapassou 8min - matando processo e navegadores headless orfaos"
                try { $proc.Kill($true) } catch { try { $proc.Kill() } catch {} }
                # Mata navegadores headless orfaos escutando na porta de CDP (9334)
                # pra nao deixar msedge/chrome fantasma que trava o proximo ciclo.
                try {
                    $cdpPids = Get-NetTCPConnection -LocalPort 9334 -ErrorAction SilentlyContinue |
                               Where-Object { $_.State -eq 'Listen' -or $_.State -eq 'Established' } |
                               Select-Object -ExpandProperty OwningProcess -Unique
                    foreach ($zombiePid in $cdpPids) {
                        if ($zombiePid -gt 0) { try { Stop-Process -Id $zombiePid -Force -ErrorAction SilentlyContinue } catch {} }
                    }
                } catch {}
            }
        }
    } catch {
        Log "Erro no ciclo do watchdog (cookies): $($_.Exception.Message)"
    }
    # Sleep interrompivel: a cada 5s olha se apareceu arquivo de gatilho
    # (painel pediu "Atualizar cookies agora"). Se apareceu, apaga e sai do
    # sleep imediatamente, caindo na proxima iteracao em segundos.
    $elapsed = 0
    while ($elapsed -lt $IntervalSeconds) {
        if (Test-Path $cookieTriggerFile) {
            try { Remove-Item $cookieTriggerFile -Force -ErrorAction SilentlyContinue } catch {}
            Log "Gatilho externo de captura de cookies detectado - interrompendo sleep"
            break
        }
        Start-Sleep -Seconds 5
        $elapsed += 5
    }
}
