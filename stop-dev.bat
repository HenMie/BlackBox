@echo off
setlocal EnableExtensions

REM Usage:
REM   stop-dev.bat
REM
REM What it does:
REM   - Stops Docker infra defined in docker-compose.dev.yml
REM   - Stops backend/frontend processes started from this repository

set "ROOT_DIR=%~dp0"
set "COMPOSE_FILE=%ROOT_DIR%docker-compose.dev.yml"

if not exist "%COMPOSE_FILE%" (
  echo [Error] Missing docker-compose.dev.yml: "%COMPOSE_FILE%"
  exit /b 1
)

echo [BlackBox] Stopping development environment...

taskkill /FI "WINDOWTITLE eq BlackBox Backend*" /T /F >nul 2>nul
taskkill /FI "WINDOWTITLE eq BlackBox Frontend*" /T /F >nul 2>nul

where docker >nul 2>nul
if errorlevel 1 (
  echo [Warn] Docker CLI not found, skip container shutdown.
) else (
  docker compose -f "%COMPOSE_FILE%" down >nul 2>nul
)

echo [Step] Stopping backend/frontend processes started from this repo...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$root = [System.IO.Path]::GetFullPath('%ROOT_DIR%').TrimEnd('\');" ^
  "$targetPids = New-Object 'System.Collections.Generic.HashSet[int]';" ^
  "$ports = 3000, 8000;" ^
  "foreach ($port in $ports) {" ^
  "  $listeners = Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue;" ^
  "  foreach ($conn in $listeners) {" ^
  "    $owner = Get-CimInstance Win32_Process -Filter ('ProcessId=' + $conn.OwningProcess) -ErrorAction SilentlyContinue;" ^
  "    if ($owner -and $owner.CommandLine -and $owner.CommandLine -like ('*' + $root + '*')) {" ^
  "      [void]$targetPids.Add([int]$conn.OwningProcess);" ^
  "    }" ^
  "  }" ^
  "}" ^
  "$procs = Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine };" ^
  "foreach ($proc in $procs) {" ^
  "  $cmd = $proc.CommandLine;" ^
  "  if ($cmd -notlike ('*' + $root + '*')) { continue }" ^
  "  $isBackend = ($cmd -like '*uvicorn*') -and ($cmd -like '*app.main:app*');" ^
  "  $isFrontend = ($cmd -like '*next*dev*') -or (($cmd -like '*npm*') -and ($cmd -like '*run*dev*'));" ^
  "  if ($isBackend -or $isFrontend) { [void]$targetPids.Add([int]$proc.ProcessId) }" ^
  "}" ^
  "if ($targetPids.Count -eq 0) { Write-Host '[Info] No repo-owned backend/frontend process found.' }" ^
  "foreach ($targetPid in $targetPids) {" ^
  "  try {" ^
  "    Stop-Process -Id $targetPid -Force -ErrorAction Stop;" ^
  "    Write-Host ('[Info] Stopped PID ' + $targetPid)" ^
  "  } catch {" ^
  "    Write-Host ('[Warn] Failed to stop PID ' + $targetPid + ': ' + $_.Exception.Message)" ^
  "  }" ^
  "}" ^
  "for ($i = 1; $i -le 5; $i++) {" ^
  "  $remaining = @();" ^
  "  foreach ($port in $ports) {" ^
  "    $listeners = Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue;" ^
  "    foreach ($conn in $listeners) {" ^
  "      $owner = Get-CimInstance Win32_Process -Filter ('ProcessId=' + $conn.OwningProcess) -ErrorAction SilentlyContinue;" ^
  "      if ($owner -and $owner.CommandLine -and $owner.CommandLine -like ('*' + $root + '*')) {" ^
  "        $remaining += ('port=' + $port + ',pid=' + $conn.OwningProcess);" ^
  "      }" ^
  "    }" ^
  "  }" ^
  "  if ($remaining.Count -eq 0) { break }" ^
  "  Start-Sleep -Milliseconds 400;" ^
  "}" ^
  "foreach ($port in $ports) {" ^
  "  $listeners = Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue;" ^
  "  foreach ($conn in $listeners) {" ^
  "    $owner = Get-CimInstance Win32_Process -Filter ('ProcessId=' + $conn.OwningProcess) -ErrorAction SilentlyContinue;" ^
  "    if ($owner -and $owner.CommandLine -and $owner.CommandLine -like ('*' + $root + '*')) {" ^
  "      Write-Host ('[Warn] Port ' + $port + ' still in use by repo-owned PID ' + $conn.OwningProcess + '. Retry stop-dev.bat if needed.')" ^
  "    }" ^
  "  }" ^
  "}"

echo [Done] Development environment stopped.
exit /b 0
