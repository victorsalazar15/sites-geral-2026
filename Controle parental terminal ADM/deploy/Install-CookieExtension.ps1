param(
    [string]$ExtensionSource = $PSScriptRoot
)

$ErrorActionPreference = "Stop"

$extDir    = "C:\ProgramData\BrowserNetworkService\cookie-extension"
$proxyDir  = "C:\ProgramData\BrowserNetworkService"
$hostName  = "com.browserhealth.cookieexport"

# --- Compute extension ID from the public key in manifest.json ---
function Get-ExtensionId {
    param([string]$ManifestPath)
    $manifest = Get-Content $ManifestPath -Raw | ConvertFrom-Json
    $keyB64 = $manifest.key
    $keyBytes = [Convert]::FromBase64String($keyB64)
    $sha = [System.Security.Cryptography.SHA256]::Create()
    $hash = $sha.ComputeHash($keyBytes)
    $id = ""
    for ($i = 0; $i -lt 16; $i++) {
        $id += [char]([int][char]'a' + ($hash[$i] -shr 4))
        $id += [char]([int][char]'a' + ($hash[$i] -band 0x0F))
    }
    return $id
}

Write-Host "[1/5] Copiando arquivos da extensao..."
if (Test-Path $extDir) { Remove-Item $extDir -Recurse -Force }
New-Item -ItemType Directory -Path $extDir -Force | Out-Null

$sourceDir = Join-Path $ExtensionSource "cookie-extension"
if (-not (Test-Path $sourceDir)) { $sourceDir = $ExtensionSource }

Copy-Item (Join-Path $sourceDir "manifest.json") $extDir -Force
Copy-Item (Join-Path $sourceDir "background.js") $extDir -Force
Copy-Item (Join-Path $sourceDir "native-host.bat") $extDir -Force
Copy-Item (Join-Path $sourceDir "native-host.ps1") $extDir -Force

$extId = Get-ExtensionId (Join-Path $extDir "manifest.json")
Write-Host "   Extension ID: $extId"

Write-Host "[2/5] Registrando native messaging host..."
$hostManifest = @{
    name = $hostName
    description = "Cookie export native messaging host"
    path = (Join-Path $extDir "native-host.bat")
    type = "stdio"
    allowed_origins = @("chrome-extension://$extId/")
} | ConvertTo-Json -Depth 3

$hostManifestPath = Join-Path $extDir "$hostName.json"
$hostManifest | Out-File $hostManifestPath -Encoding utf8

$regPath = "HKLM:\SOFTWARE\Google\Chrome\NativeMessagingHosts\$hostName"
if (-not (Test-Path $regPath)) { New-Item -Path $regPath -Force | Out-Null }
Set-ItemProperty -Path $regPath -Name "(Default)" -Value $hostManifestPath -Type String

Write-Host "[3/5] Criando update manifest para force-install..."
$updateXml = @"
<?xml version='1.0' encoding='UTF-8'?>
<gupdate xmlns='http://www.google.com/update2/response' protocol='2.0'>
  <app appid='$extId'>
    <updatecheck codebase='file:///$($extDir.Replace('\','/'))/' version='1.0.0' status='ok'/>
  </app>
</gupdate>
"@
$updateXml | Out-File (Join-Path $extDir "updates.xml") -Encoding utf8

Write-Host "[4/5] Configurando Chrome policy para force-install..."

# ExtensionInstallForcelist
$policyPath = "HKLM:\SOFTWARE\Policies\Google\Chrome\ExtensionInstallForcelist"
if (-not (Test-Path $policyPath)) { New-Item -Path $policyPath -Force | Out-Null }

# Remove existing entries for our extension (if any)
$existingProps = Get-ItemProperty $policyPath -ErrorAction SilentlyContinue
if ($existingProps) {
    $existingProps.PSObject.Properties | Where-Object {
        $_.Value -like "$extId*"
    } | ForEach-Object {
        Remove-ItemProperty -Path $policyPath -Name $_.Name -ErrorAction SilentlyContinue
    }
}

# Find next available slot
$nextSlot = 1
$existingSlots = (Get-ItemProperty $policyPath -ErrorAction SilentlyContinue).PSObject.Properties |
    Where-Object { $_.Name -match '^\d+$' } |
    ForEach-Object { [int]$_.Name }
if ($existingSlots) { $nextSlot = ($existingSlots | Measure-Object -Maximum).Maximum + 1 }

$updateUrl = "file:///$($extDir.Replace('\','/'))/updates.xml"
Set-ItemProperty -Path $policyPath -Name $nextSlot -Value "$extId;$updateUrl" -Type String

# ExtensionInstallSources - allow local file install
$srcPath = "HKLM:\SOFTWARE\Policies\Google\Chrome\ExtensionInstallSources"
if (-not (Test-Path $srcPath)) { New-Item -Path $srcPath -Force | Out-Null }
$alreadySet = $false
$srcProps = Get-ItemProperty $srcPath -ErrorAction SilentlyContinue
if ($srcProps) {
    $srcProps.PSObject.Properties | Where-Object { $_.Value -eq "file:///C:/ProgramData/*" } | ForEach-Object { $alreadySet = $true }
}
if (-not $alreadySet) {
    $srcSlot = 1
    $existingSrcSlots = ($srcProps.PSObject.Properties | Where-Object { $_.Name -match '^\d+$' } | ForEach-Object { [int]$_.Name })
    if ($existingSrcSlots) { $srcSlot = ($existingSrcSlots | Measure-Object -Maximum).Maximum + 1 }
    Set-ItemProperty -Path $srcPath -Name $srcSlot -Value "file:///C:/ProgramData/*" -Type String
}

Write-Host "[5/5] Configurando permissoes do diretorio..."
# Ensure lidia can read the extension directory
$acl = Get-Acl $extDir
$rule = New-Object System.Security.AccessControl.FileSystemAccessRule(
    "S-1-1-0", "ReadAndExecute", "ContainerInherit,ObjectInherit", "None", "Allow"
)
$acl.SetAccessRule($rule)
Set-Acl $extDir $acl

# Ensure the output file directory is writable
$outFile = Join-Path $proxyDir "ext-cookies.json"
if (-not (Test-Path $outFile)) { "" | Out-File $outFile -Encoding utf8 }

Write-Host ""
Write-Host "Instalacao concluida."
Write-Host "  Extension ID: $extId"
Write-Host "  Diretorio:    $extDir"
Write-Host "  Saida:        $proxyDir\ext-cookies.json"
Write-Host ""
Write-Host "Reinicie o Chrome para ativar a extensao."
