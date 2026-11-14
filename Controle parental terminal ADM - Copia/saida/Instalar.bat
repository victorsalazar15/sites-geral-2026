@echo off
setlocal
set SCRIPT_DIR=%~dp0

net session >nul 2>&1
if %errorlevel% NEQ 0 (
    powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)

powershell -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "%SCRIPT_DIR%Install-ProxyFilter.ps1" -PayloadDir "%SCRIPT_DIR%." -ApiBase "https://controle.confiaro.com" -ListenPort 8890 -RefreshSeconds 60 -Version "1.2.10"
if %errorlevel% NEQ 0 exit /b 1

powershell -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "%SCRIPT_DIR%Install-Watchdog.ps1" -PayloadDir "%SCRIPT_DIR%watchdog-payload" -ApiBase "https://controle.confiaro.com" -ListenPort 8890 -RefreshSeconds 60 -WatchdogIntervalSeconds 300
if %errorlevel% NEQ 0 exit /b 1

powershell -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "%SCRIPT_DIR%Install-Updater.ps1" -PayloadDir "%SCRIPT_DIR%updater-payload"
exit /b
