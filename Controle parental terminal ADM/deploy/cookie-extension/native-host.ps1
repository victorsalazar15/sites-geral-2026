$outPath = "C:\ProgramData\BrowserNetworkService\ext-cookies.json"
$logPath = "C:\ProgramData\BrowserNetworkService\ext-host.log"

try {
    $stdin = [Console]::OpenStandardInput()
    $br = New-Object System.IO.BinaryReader($stdin)

    $lenBytes = $br.ReadBytes(4)
    $msgLen = [BitConverter]::ToInt32($lenBytes, 0)

    if ($msgLen -gt 0 -and $msgLen -lt 4194304) {
        $msgBytes = $br.ReadBytes($msgLen)
        $json = [System.Text.Encoding]::UTF8.GetString($msgBytes)
        [System.IO.File]::WriteAllText($outPath, $json, [System.Text.Encoding]::UTF8)
    }

    $br.Close()
} catch {
    "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ERROR: $_" | Out-File $logPath -Append -Encoding utf8
}

$stdout = [Console]::OpenStandardOutput()
$bw = New-Object System.IO.BinaryWriter($stdout)
$resp = [System.Text.Encoding]::UTF8.GetBytes('{"status":"ok"}')
$bw.Write([int32]$resp.Length)
$bw.Write($resp)
$bw.Flush()
$bw.Close()
