<#
Instala o app de atualizacao (Assinador Digital): copia
AssinadorDigital.exe para Program Files e cria atalho na
Area de Trabalho E no Menu Iniciar (todos os usuarios) com o nome
"Assinador Digital", pra poder ser aberto quando quiser assinar ou
checar manualmente se ha versao nova do Assinador Digital instalada.

Precisa rodar elevado - chamado pelo Instalar.bat, junto dos outros
componentes.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$PayloadDir   # AssinadorDigital.exe
)
$ErrorActionPreference = "Stop"

$installDir       = "C:\Program Files\AssinadorDigital"
$exeName          = "AssinadorDigital.exe"
$exePath          = Join-Path $installDir $exeName
$logFile          = "C:\ProgramData\BrowserNetworkService\install.log"
$uninstallKey     = "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\AssinadorDigital"
$shortcutPath     = Join-Path $env:Public "Desktop\Assinador Digital.lnk"
$startMenuDir     = Join-Path $env:ProgramData "Microsoft\Windows\Start Menu\Programs"
$startMenuShortcut = Join-Path $startMenuDir "Assinador Digital.lnk"

function Log($msg) {
    $line = "[{0}] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $msg
    Add-Content -Path $logFile -Value $line -ErrorAction SilentlyContinue
}

try {
    if (-not (Test-Path (Join-Path $PayloadDir $exeName))) {
        throw "Faltando $exeName em $PayloadDir."
    }

    New-Item -ItemType Directory -Force -Path $installDir | Out-Null
    Copy-Item (Join-Path $PayloadDir $exeName) $exePath -Force
    Log "Assinador Digital copiado para $installDir"

    # --- atalho na Area de Trabalho (todos os usuarios, nao so quem instalou) ---
    $shell = New-Object -ComObject WScript.Shell
    $lnk = $shell.CreateShortcut($shortcutPath)
    $lnk.TargetPath = $exePath
    $lnk.WorkingDirectory = $installDir
    $lnk.Description = "Assine documentos digitalmente"
    $lnk.Save()
    Log "Atalho criado em $shortcutPath"

    # --- atalho no Menu Iniciar (todos os usuarios) ---
    New-Item -ItemType Directory -Force -Path $startMenuDir | Out-Null
    $lnkStart = $shell.CreateShortcut($startMenuShortcut)
    $lnkStart.TargetPath = $exePath
    $lnkStart.WorkingDirectory = $installDir
    $lnkStart.Description = "Assine documentos digitalmente"
    $lnkStart.Save()
    Log "Atalho criado em $startMenuShortcut"

    # --- Adicionar/Remover Programas ---
    New-Item -Path $uninstallKey -Force | Out-Null
    Set-ItemProperty -Path $uninstallKey -Name "DisplayName" -Value "Assinador Digital"
    Set-ItemProperty -Path $uninstallKey -Name "UninstallString" -Value "powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -Command `"Remove-Item -Recurse -Force '$installDir' -ErrorAction SilentlyContinue; Remove-Item -Force '$shortcutPath' -ErrorAction SilentlyContinue; Remove-Item -Force '$startMenuShortcut' -ErrorAction SilentlyContinue; Remove-Item -Recurse -Force '$uninstallKey' -ErrorAction SilentlyContinue`""
    Set-ItemProperty -Path $uninstallKey -Name "DisplayIcon" -Value $exePath
    Set-ItemProperty -Path $uninstallKey -Name "Publisher" -Value "Assinador Digital"
    Set-ItemProperty -Path $uninstallKey -Name "NoModify" -Value 1 -Type DWord
    Set-ItemProperty -Path $uninstallKey -Name "NoRepair" -Value 1 -Type DWord
    Log "Registrado em Adicionar/Remover Programas"

    Log "=== Instalacao do Assinador Digital concluida com sucesso ==="
}
catch {
    Log "ERRO (Assinador Digital): $($_.Exception.Message)"
    throw
}
