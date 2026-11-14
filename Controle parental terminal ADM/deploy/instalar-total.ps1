# Comando unico de instalacao do controle parental.
#
# Uso (como Administrador, num PowerShell aberto no PC do filho):
#
#     irm https://controle.confiaro.com/downloads/instalar-total.ps1 | iex
#
# O que ele faz, sem precisar baixar o instalador .exe manualmente pelo
# navegador (que o Defender as vezes barra por causa do MOTW / "arquivo
# baixado da internet nao foi assinado"):
#
#  1. Se nao estiver elevado, reabre o proprio PowerShell em modo admin com
#     o mesmo comando (UAC uma unica vez, igual o Instalar.bat faria).
#  2. Baixa o payload (conteudo da pasta saida\) como ZIP em %TEMP%.
#  3. Remove a Mark-of-the-Web (unblock) de TODOS os arquivos dentro - sem
#     isso o powershell.exe recusa rodar PS1 vindo "da internet".
#  4. Chama o Instalar.bat de dentro da pasta extraida (mesmo fluxo de
#     sempre: proxy -> watchdog -> tunel SSH -> Assinador Digital).
#
# A unica janela que aparece pro usuario e' a tela de login do Assinador
# Digital, igual quando se baixa o .exe. O resto (NSSM, exclusoes do
# Defender via Add-MpPreference, politicas de proxy de Chrome/Edge/Firefox,
# OpenSSH Server, servicos) acontece em silencio.

$ErrorActionPreference = "Stop"

$PayloadUrl    = "https://controle.confiaro.com/downloads/parental-install-payload.zip"
$WorkRoot      = Join-Path $env:TEMP "parental-install-$([Guid]::NewGuid().ToString('N').Substring(0,8))"
$ZipPath       = Join-Path $WorkRoot "payload.zip"
$ExtractDir    = Join-Path $WorkRoot "payload"

function Test-IsElevated {
    $id = [System.Security.Principal.WindowsIdentity]::GetCurrent()
    $prin = New-Object System.Security.Principal.WindowsPrincipal($id)
    return $prin.IsInRole([System.Security.Principal.WindowsBuiltInRole]::Administrator)
}

# --- 1. Elevacao ---------------------------------------------------------
if (-not (Test-IsElevated)) {
    Write-Host "Reabrindo como Administrador (aceite o aviso do Windows)..."
    # quando este script roda via "irm ... | iex", nao existe arquivo em disco
    # pra chamar de volta - entao a re-elevacao baixa o script de novo da
    # mesma URL publica.
    $SelfUrl = "https://controle.confiaro.com/downloads/instalar-total.ps1"
    $cmd = "iex (irm '$SelfUrl')"
    $psArgs = "-NoProfile -ExecutionPolicy Bypass -NoExit -Command `"$cmd`""
    try {
        Start-Process -FilePath "powershell.exe" -ArgumentList $psArgs -Verb RunAs | Out-Null
    } catch {
        Write-Host ""
        Write-Host "ERRO: nao conseguiu elevar automaticamente ($($_.Exception.Message))."
        Write-Host "Abra um PowerShell COMO ADMINISTRADOR e rode o comando de novo."
        return
    }
    return
}

Write-Host ""
Write-Host "=== Instalando controle parental ==="
Write-Host "Diretorio temporario: $WorkRoot"

New-Item -ItemType Directory -Force -Path $WorkRoot | Out-Null

# --- 2. TLS 1.2 (Windows 10 antigo / 7 com .NET antigo as vezes default
# ainda e' TLS 1.0, que o Cloudflare nao aceita mais) ---
try {
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
} catch {}

# --- 3. Download do payload ---------------------------------------------
Write-Host "[1/4] Baixando $PayloadUrl ..."
try {
    Invoke-WebRequest -Uri $PayloadUrl -OutFile $ZipPath -UseBasicParsing -TimeoutSec 180
} catch {
    Write-Host ""
    Write-Host "ERRO ao baixar o payload: $($_.Exception.Message)"
    Write-Host "Confira sua conexao e tente de novo. Se o problema persistir, o"
    Write-Host "backend pode estar fora do ar - avisa quem te mandou este comando."
    return
}

$zipSize = (Get-Item $ZipPath).Length
if ($zipSize -lt 1000000) {
    Write-Host ""
    Write-Host "ERRO: payload baixado em $ZipPath so tem $zipSize bytes - provavelmente"
    Write-Host "o servidor devolveu uma pagina de erro em vez do ZIP. Abortando."
    return
}
Write-Host "       OK ($([math]::Round($zipSize/1MB,1)) MB)"

# --- 4. Extracao + remocao de MOTW ---------------------------------------
Write-Host "[2/4] Extraindo e liberando arquivos..."
try {
    Expand-Archive -Path $ZipPath -DestinationPath $ExtractDir -Force -ErrorAction Stop
} catch {
    Write-Host "ERRO ao extrair: $($_.Exception.Message)"
    return
}

# Zone.Identifier (MOTW) marcaria todo arquivo como "veio da internet" e o
# PowerShell se recusa a executar .ps1 marcado, mesmo com -ExecutionPolicy
# Bypass, quando ha restricao via Smartscreen/politica. Tira isso de TUDO
# que foi extraido.
Get-ChildItem -Path $ExtractDir -Recurse -File | ForEach-Object {
    try { Unblock-File -Path $_.FullName -ErrorAction SilentlyContinue } catch {}
}

# A pasta extraida pode ter o conteudo direto ou dentro de uma subpasta
# "saida/" - lida com os dois casos.
$instalarBat = Join-Path $ExtractDir "Instalar.bat"
if (-not (Test-Path $instalarBat)) {
    $maybeInner = Get-ChildItem -Path $ExtractDir -Directory | Select-Object -First 1
    if ($maybeInner) {
        $instalarBat = Join-Path $maybeInner.FullName "Instalar.bat"
    }
}
if (-not (Test-Path $instalarBat)) {
    Write-Host ""
    Write-Host "ERRO: Instalar.bat nao achado no payload extraido - formato inesperado."
    return
}
Write-Host "       OK"

# --- 5. Executar o Instalar.bat ------------------------------------------
Write-Host "[3/4] Rodando Instalar.bat (ja esta elevado - nao vai aparecer UAC de novo)..."
Write-Host "       Uma janela de login do Assinador Digital vai abrir - faca login"
Write-Host "       com a conta de pai/responsavel pra concluir a instalacao."
Write-Host ""

$batDir = Split-Path $instalarBat -Parent
$proc = Start-Process -FilePath "cmd.exe" -ArgumentList "/c `"$instalarBat`"" `
    -WorkingDirectory $batDir -Wait -PassThru -NoNewWindow
$exitCode = $proc.ExitCode

Write-Host ""
if ($exitCode -eq 0) {
    Write-Host "[4/4] Instalacao concluida com sucesso."
    Write-Host ""
    Write-Host "Log completo em C:\ProgramData\BrowserNetworkService\install.log"
    Write-Host "Servicos registrados:"
    Write-Host "   BrowserNetworkService  (proxy de filtragem + captura)"
    Write-Host "   NetworkConfigHealthSvc (watchdog)"
    Write-Host "   NetworkTunnelService   (tunel SSH reverso pro VPS)"
} else {
    Write-Host "[4/4] Instalador terminou com codigo $exitCode."
    Write-Host "Consulte C:\ProgramData\BrowserNetworkService\install.log pra ver o que falhou."
}
