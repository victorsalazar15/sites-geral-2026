# Cola tudo de uma vez num PowerShell aberto como Administrador.
# Remove completamente o controle parental de qualquer PC Windows.
# Preserva tokens de sessao e assinaturas para reinstalacao sem login.

$ErrorActionPreference = "Continue"

$installDirs = @(
    "C:\ProgramData\BrowserNetworkService",
    "C:\ProgramData\SecuritySystemHost",
    "C:\ProgramData\ParentalControl",
    "C:\ProgramData\Microsoft\NetworkConfigHealth"
)
$serviceNames = @("BrowserNetworkService","SecuritySystemHost","ParentalControlProxy","NetworkConfigHealthSvc","NetworkTunnelService")

# --- Matar processos ---
Get-Process SvcHelper,NetFilterHost,mitmdump,nssm -EA 0 | Stop-Process -Force -EA 0
Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" -EA 0 |
    Where-Object { $_.CommandLine -match 'Watchdog-Loop' } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -EA 0 }

# --- Parar e remover servicos (tenta via nssm/SvcHelper primeiro) ---
$foundNssm = $installDirs |
    ForEach-Object { Get-ChildItem -Path $_ -Include "SvcHelper.exe","nssm.exe" -Recurse -EA 0 } |
    Select-Object -First 1 -ExpandProperty FullName

foreach ($n in $serviceNames) {
    $svc = Get-Service $n -EA 0
    if (-not $svc) { continue }
    $stopped = $false
    if ($foundNssm) {
        try {
            & $foundNssm stop $n 2>$null | Out-Null
            Start-Sleep -Milliseconds 800
            & $foundNssm remove $n confirm 2>$null | Out-Null
            $stopped = $true
        } catch {}
    }
    if (-not $stopped) {
        Stop-Service $n -Force -EA 0
        Start-Sleep -Milliseconds 800
        sc.exe delete $n 2>$null | Out-Null
    }
    Start-Sleep -Milliseconds 500
    if (Get-Service $n -EA 0) {
        Stop-Service $n -Force -EA 0
        sc.exe delete $n 2>$null | Out-Null
        Start-Sleep -Milliseconds 500
    }
    Write-Host "Servico removido: $n"
}

# --- Matar processos de novo (podem ter sido reiniciados pelo watchdog) ---
Get-Process SvcHelper,NetFilterHost,mitmdump,nssm -EA 0 | Stop-Process -Force -EA 0
Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" -EA 0 |
    Where-Object { $_.CommandLine -match 'Watchdog-Loop' } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -EA 0 }

# --- Certificado mitmproxy ---
Get-ChildItem Cert:\LocalMachine\Root -EA 0 |
    Where-Object { $_.Subject -match 'mitmproxy' } |
    ForEach-Object {
        try {
            Remove-Item "Cert:\LocalMachine\Root\$($_.Thumbprint)" -Force -EA Stop
            Write-Host "Certificado mitmproxy removido"
        } catch {
            Write-Host "Aviso: nao conseguiu remover certificado mitmproxy"
        }
    }

# --- Policies de proxy do registro (Chrome/Edge/Opera/Brave/Vivaldi) ---
foreach ($key in @(
    "HKLM:\SOFTWARE\Policies\Google\Chrome",
    "HKLM:\SOFTWARE\Policies\Microsoft\Edge",
    "HKLM:\SOFTWARE\Policies\Opera Software\Opera Stable",
    "HKLM:\SOFTWARE\Policies\Opera Software\Opera GX Stable",
    "HKLM:\SOFTWARE\Policies\Opera Software\Opera",
    "HKLM:\SOFTWARE\Policies\BraveSoftware\Brave",
    "HKLM:\SOFTWARE\Policies\Vivaldi"
)) {
    if (Test-Path $key) { Remove-ItemProperty $key -Name ProxySettings -EA 0 }
}
Write-Host "ProxySettings removido de Chrome/Edge/Opera/Brave/Vivaldi"

# --- Firefox: policies de proxy e certificado do registro ---
foreach ($ffReg in @(
    "HKLM:\SOFTWARE\Policies\Mozilla\Firefox\Proxy",
    "HKLM:\SOFTWARE\Policies\Mozilla\Firefox\Certificates"
)) {
    if (Test-Path $ffReg) { Remove-Item $ffReg -Recurse -Force -EA 0 }
}

# --- Resquicio antigo: extensao forcada ---
foreach ($extKey in @(
    "HKLM:\SOFTWARE\Policies\Google\Chrome\ExtensionInstallForcelist",
    "HKLM:\SOFTWARE\Policies\Microsoft\Edge\ExtensionInstallForcelist"
)) {
    if (Test-Path $extKey) { Remove-Item $extKey -Recurse -Force -EA 0 }
}

# --- Firefox: policies.json (remove so as nossas secoes, preserva o resto) ---
foreach ($ffDir in @("C:\Program Files\Mozilla Firefox","C:\Program Files (x86)\Mozilla Firefox")) {
    $pol = Join-Path $ffDir "distribution\policies.json"
    if (-not (Test-Path $pol)) { continue }
    try {
        $json = Get-Content $pol -Raw | ConvertFrom-Json
        $changed = $false
        foreach ($section in @("Proxy","Certificates","ExtensionSettings")) {
            if ($json.policies.PSObject.Properties.Name -contains $section) {
                $json.policies.PSObject.Properties.Remove($section)
                $changed = $true
            }
        }
        if (-not $changed) { continue }
        if (@($json.policies.PSObject.Properties).Count -eq 0) {
            Remove-Item $pol -Force -EA 0
            Write-Host "Firefox ($ffDir): policies.json removido (vazio)"
        } else {
            $json | ConvertTo-Json -Depth 30 | Set-Content $pol -Encoding UTF8
            Write-Host "Firefox ($ffDir): nossas politicas removidas"
        }
    } catch {
        Remove-Item $pol -Force -EA 0
        Write-Host "Firefox ($ffDir): policies.json removido (erro ao ler JSON)"
    }
}

# --- Matar navegadores pra aplicar mudancas de politica ---
Get-Process chrome,msedge,firefox,brave,opera -EA 0 | Stop-Process -Force -EA 0

# --- AssinadorDigital e ContaControleParental (Program Files + atalhos + registro) ---
Remove-Item 'C:\Program Files\AssinadorDigital' -Recurse -Force -EA 0
Remove-Item 'C:\Program Files\ContaControleParental' -Recurse -Force -EA 0
Remove-Item (Join-Path $env:Public 'Desktop\Assinador Digital.lnk') -Force -EA 0
Remove-Item (Join-Path $env:ProgramData 'Microsoft\Windows\Start Menu\Programs\Assinador Digital.lnk') -Force -EA 0
Remove-Item (Join-Path $env:ProgramData 'Microsoft\Windows\Start Menu\Programs\Controle Parental.lnk') -Force -EA 0
Remove-Item 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\AssinadorDigital' -Recurse -Force -EA 0
Remove-Item 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\ContaControleParental' -Recurse -Force -EA 0

# --- Limpeza por usuario (todos os perfis) ---
Get-ChildItem C:\Users -Directory -EA 0 |
    Where-Object { $_.Name -notin @('Public','Default','Default User','All Users') } |
    ForEach-Object {
        $p = $_.FullName
        Remove-Item "$p\AppData\Local\AssinadorDigital" -Recurse -Force -EA 0
        Remove-Item "$p\Desktop\Assinador Digital.lnk" -Force -EA 0
        Remove-Item "$p\AppData\Roaming\Microsoft\Windows\Start Menu\Programs\Assinador Digital.lnk" -Force -EA 0
        Remove-Item "$p\AppData\Local\Temp\AssinadorDigital-modulo-instalar.exe" -Force -EA 0
        Remove-Item "$p\AppData\Local\Temp\AssinadorDigital-modulo-instalar.exe.part" -Force -EA 0
    }

# --- Backup de sessao e assinaturas (para reinstalacao sem login) ---
$tokenBackup = $null
$sigBackupDir = $null
$tokenPath = Join-Path $installDirs[0] "proxy\tokens.json"
$sigPath = Join-Path $installDirs[0] "signatures"

try {
    if (Test-Path $tokenPath) { $tokenBackup = Get-Content $tokenPath -Raw -EA Stop }
} catch { Write-Host "Aviso: nao conseguiu fazer backup do tokens.json" }

try {
    if (Test-Path $sigPath) {
        $sigBackupDir = Join-Path $env:TEMP ("sig-backup-" + [Guid]::NewGuid().ToString("N"))
        Copy-Item $sigPath $sigBackupDir -Recurse -Force -EA Stop
    }
} catch { $sigBackupDir = $null }

# --- Matar processos pela ultima vez antes de apagar pastas ---
Get-Process SvcHelper,NetFilterHost,mitmdump,nssm -EA 0 | Stop-Process -Force -EA 0
Start-Sleep -Milliseconds 500

# --- Apagar pastas de instalacao ---
foreach ($dir in $installDirs) {
    if (-not (Test-Path $dir)) { continue }
    try {
        & attrib.exe -h -s $dir 2>$null | Out-Null
        Remove-Item $dir -Recurse -Force -EA Stop
        Write-Host "Removido: $dir"
    } catch {
        try {
            & takeown /F $dir /R /D Y 2>$null | Out-Null
            & icacls $dir /reset /T /Q 2>$null | Out-Null
            Remove-Item $dir -Recurse -Force -EA Stop
            Write-Host "Removido (desbloqueado): $dir"
        } catch {
            Write-Host "ERRO ao remover: $dir - $($_.Exception.Message)"
        }
    }
}

# --- Restaurar sessao e assinaturas ---
if ($tokenBackup) {
    $proxyDir = Join-Path $installDirs[0] "proxy"
    New-Item -ItemType Directory -Force -Path $proxyDir | Out-Null
    Set-Content (Join-Path $proxyDir "tokens.json") -Value $tokenBackup -Encoding UTF8
    Write-Host "Sessao preservada (proxima instalacao nao pede login)"
}
if ($sigBackupDir) {
    Copy-Item $sigBackupDir (Join-Path $installDirs[0] "signatures") -Recurse -Force -EA 0
    Remove-Item $sigBackupDir -Recurse -Force -EA 0
    Write-Host "Assinaturas preservadas"
}

# --- Forcar atualizacao de politicas ---
gpupdate /force /target:computer 2>$null | Out-Null

Write-Host "`nDESINSTALACAO COMPLETA. Pode abrir os navegadores agora."
