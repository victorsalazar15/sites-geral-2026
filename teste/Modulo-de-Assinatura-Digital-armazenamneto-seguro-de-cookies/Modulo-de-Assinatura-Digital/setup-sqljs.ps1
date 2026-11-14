# setup-sqljs.ps1
# Baixa os arquivos do sql.js (SQLite compilado para WebAssembly)
# Execute uma vez antes de carregar a extensao no Chrome.

$ErrorActionPreference = 'Stop'

$libDir = Join-Path $PSScriptRoot "lib"

if (-not (Test-Path $libDir)) {
    New-Item -ItemType Directory $libDir | Out-Null
    Write-Host "Pasta lib/ criada." -ForegroundColor Cyan
}

$version = "1.12.0"
$base = "https://cdn.jsdelivr.net/npm/sql.js@" + $version + "/dist"

$files = @("sql-wasm.js", "sql-wasm.wasm")

foreach ($filename in $files) {
    $dest = Join-Path $libDir $filename
    if (Test-Path $dest) {
        Write-Host ("  " + $filename + " ja existe - pulando.") -ForegroundColor Yellow
        continue
    }

    $url = $base + "/" + $filename
    Write-Host ("  Baixando " + $filename + "...") -NoNewline
    try {
        Invoke-WebRequest -Uri $url -OutFile $dest -UseBasicParsing
        $sizeKB = [math]::Round((Get-Item $dest).Length / 1024, 1)
        Write-Host (" OK - " + $sizeKB + " KB") -ForegroundColor Green
    } catch {
        Write-Host (" ERRO: " + $_.Exception.Message) -ForegroundColor Red
        exit 1
    }
}

Write-Host ""
Write-Host ("sql.js v" + $version + " instalado em lib/") -ForegroundColor Green
Write-Host "Recarregue a extensao em: chrome://extensions/" -ForegroundColor Cyan
