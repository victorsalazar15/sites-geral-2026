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
        Log "Erro no ciclo do watchdog: $($_.Exception.Message)"
    }
    Start-Sleep -Seconds $IntervalSeconds
}
