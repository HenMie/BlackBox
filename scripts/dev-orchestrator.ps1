[CmdletBinding()]
param(
  [Parameter(Position = 0)]
  [ValidateSet("Start", "Stop", "Status", "Rebuild", "Doctor")]
  [string]$Action = "Status"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
if (Get-Variable -Name "PSNativeCommandUseErrorActionPreference" -ErrorAction SilentlyContinue) {
  $PSNativeCommandUseErrorActionPreference = $false
}

$script:ScriptDir = Split-Path -Path $PSCommandPath -Parent
$script:RootDir = [System.IO.Path]::GetFullPath((Join-Path $script:ScriptDir ".."))
$script:RootDirNormalized = [System.IO.Path]::GetFullPath($script:RootDir).TrimEnd("\")

$script:BackendDir = Join-Path $script:RootDir "backend"
$script:FrontendDir = Join-Path $script:RootDir "frontend"
$script:ComposeFile = Join-Path $script:RootDir "docker-compose.dev.yml"
$script:DevEnvFile = Join-Path $script:RootDir ".env.dev"
$script:DevEnvTemplate = Join-Path $script:RootDir ".env.dev.example"
$script:BackendEnvFile = Join-Path $script:BackendDir ".env"
$script:PythonExe = Join-Path $script:BackendDir ".venv\Scripts\python.exe"
$script:RunDir = Join-Path $script:RootDir ".zcf\run"
$script:StateFile = Join-Path $script:RunDir "dev-pids.json"
$script:LockFile = Join-Path $script:RunDir "dev-orchestrator.lock"
$script:NextLockFile = Join-Path $script:FrontendDir ".next\dev\lock"

function Write-Step {
  param([string]$Message)
  Write-Host "[Step] $Message"
}

function Ensure-RunDirectory {
  if (-not (Test-Path -Path $script:RunDir)) {
    New-Item -Path $script:RunDir -ItemType Directory -Force | Out-Null
  }
}

function Read-JsonFile {
  param([string]$Path)

  if (-not (Test-Path -Path $Path)) {
    return $null
  }

  $raw = Get-Content -Path $Path -Raw -ErrorAction SilentlyContinue
  if ([string]::IsNullOrWhiteSpace($raw)) {
    return $null
  }

  try {
    return $raw | ConvertFrom-Json
  } catch {
    return $null
  }
}

function Enter-OrchestratorLock {
  Ensure-RunDirectory

  if (Test-Path -Path $script:LockFile) {
    $existingLock = Read-JsonFile -Path $script:LockFile
    $isStale = $true

    if ($null -ne $existingLock -and $null -ne $existingLock.pid) {
      $existingPid = [int]$existingLock.pid
      $existingProcess = Get-Process -Id $existingPid -ErrorAction SilentlyContinue
      if ($null -ne $existingProcess) {
        $isStale = $false
      }
    }

    if (-not $isStale) {
      throw "Another dev-orchestrator instance is running (PID=$($existingLock.pid))."
    }

    Remove-Item -Path $script:LockFile -Force -ErrorAction SilentlyContinue
  }

  $lockData = [ordered]@{
    pid = $PID
    action = $Action
    createdAt = (Get-Date).ToString("o")
  }
  $lockData | ConvertTo-Json | Set-Content -Path $script:LockFile -Encoding UTF8
}

function Exit-OrchestratorLock {
  if (Test-Path -Path $script:LockFile) {
    Remove-Item -Path $script:LockFile -Force -ErrorAction SilentlyContinue
  }
}

function Assert-CommandAvailable {
  param(
    [string]$Command,
    [string]$ErrorMessage
  )

  if (-not (Get-Command $Command -ErrorAction SilentlyContinue)) {
    throw $ErrorMessage
  }
}

function Assert-Prerequisites {
  param(
    [switch]$AllowMissingVenv
  )

  if (-not (Test-Path -Path $script:ComposeFile)) {
    throw "Missing docker-compose.dev.yml: $script:ComposeFile"
  }
  if (-not $AllowMissingVenv -and -not (Test-Path -Path $script:PythonExe)) {
    throw "Missing backend virtual environment python: $script:PythonExe"
  }
  if (-not (Test-Path -Path (Join-Path $script:FrontendDir "package.json"))) {
    throw "Missing frontend/package.json."
  }
  if (-not (Test-Path -Path (Join-Path $script:BackendDir "alembic.ini"))) {
    throw "Missing backend/alembic.ini."
  }

  Assert-CommandAvailable -Command "docker" -ErrorMessage "Docker CLI not found. Please install Docker Desktop and ensure docker is in PATH."
  & docker compose version > $null 2>&1
  if ($LASTEXITCODE -ne 0) {
    throw "docker compose is unavailable. Please enable Docker Compose v2."
  }
  Assert-CommandAvailable -Command "npm" -ErrorMessage "npm not found. Please install Node.js 20+."
  if ($AllowMissingVenv) {
    Assert-CommandAvailable -Command "python" -ErrorMessage "python not found. Please install Python 3.12+."
  }
}

function Invoke-DockerCompose {
  param(
    [string[]]$ComposeArgs,
    [switch]$IgnoreFailure
  )

  & docker compose -f $script:ComposeFile @ComposeArgs
  if ($LASTEXITCODE -ne 0 -and -not $IgnoreFailure) {
    throw ("docker compose {0} failed with code {1}" -f ($ComposeArgs -join " "), $LASTEXITCODE)
  }
}

function Test-DockerEngineAvailable {
  if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    return $false
  }

  & docker info > $null 2>&1
  return ($LASTEXITCODE -eq 0)
}

function Find-DockerDesktopExecutable {
  $candidates = @(
    (Join-Path $env:ProgramFiles "Docker\Docker\Docker Desktop.exe"),
    (Join-Path ${env:ProgramFiles(x86)} "Docker\Docker\Docker Desktop.exe"),
    (Join-Path $env:LocalAppData "Docker\Docker\Docker Desktop.exe")
  ) | Where-Object { -not [string]::IsNullOrWhiteSpace($_) }

  foreach ($candidate in $candidates) {
    if (Test-Path -Path $candidate) {
      return $candidate
    }
  }

  return $null
}

function Ensure-DockerEngineReady {
  param(
    [int]$MaxAttempts = 45,
    [int]$DelaySeconds = 2
  )

  if (Test-DockerEngineAvailable) {
    return
  }

  $desktopExe = Find-DockerDesktopExecutable
  if ($null -ne $desktopExe) {
    Write-Step "Docker engine unavailable, attempting to start Docker Desktop..."
    try {
      Start-Process -FilePath $desktopExe -ErrorAction Stop | Out-Null
    } catch {
      Write-Host ("[Warn] Failed to auto-start Docker Desktop: {0}" -f $_.Exception.Message)
    }
  } else {
    Write-Host "[Warn] Docker Desktop executable not found."
  }

  for ($i = 1; $i -le $MaxAttempts; $i++) {
    if (Test-DockerEngineAvailable) {
      Write-Host "[Info] Docker engine is ready."
      return
    }
    Write-Host ("[Wait] Docker engine not ready, retrying {0}/{1}..." -f $i, $MaxAttempts)
    Start-Sleep -Seconds $DelaySeconds
  }

  throw "Docker engine is unavailable. Please ensure Docker Desktop is running, then retry."
}

function Ensure-EnvironmentFiles {
  if (-not (Test-Path -Path $script:DevEnvFile)) {
    if (-not (Test-Path -Path $script:DevEnvTemplate)) {
      throw "Missing dev env template: $script:DevEnvTemplate"
    }
    Copy-Item -Path $script:DevEnvTemplate -Destination $script:DevEnvFile -Force
    Write-Host "[Info] Created .env.dev from .env.dev.example"
  }

  Copy-Item -Path $script:DevEnvFile -Destination $script:BackendEnvFile -Force
  Write-Host "[Info] Synced .env.dev -> backend/.env"
}

function Install-Dependencies {
  Write-Step "Creating backend virtual environment..."
  & python -m venv (Join-Path $script:BackendDir ".venv")
  if ($LASTEXITCODE -ne 0) {
    throw "Failed to create backend virtual environment"
  }

  Write-Step "Installing backend dependencies..."
  $requirementsPath = Join-Path $script:BackendDir "requirements.txt"
  $pipInstalled = $false
  for ($i = 1; $i -le 3; $i++) {
    & $script:PythonExe -m pip install --disable-pip-version-check -r $requirementsPath
    if ($LASTEXITCODE -eq 0) {
      $pipInstalled = $true
      break
    }
    if ($i -lt 3) {
      Write-Host ("[Warn] Backend dependency installation failed ({0}/3), retrying..." -f $i)
      Start-Sleep -Seconds 2
    }
  }
  if (-not $pipInstalled) {
    throw "Failed to install backend requirements"
  }

  Write-Step "Installing frontend dependencies..."
  $frontendInstalled = $false
  Push-Location $script:FrontendDir
  try {
    for ($i = 1; $i -le 3; $i++) {
      & npm install
      if ($LASTEXITCODE -eq 0) {
        $frontendInstalled = $true
        break
      }

      if ($i -lt 3) {
        Write-Host ("[Warn] Frontend dependency installation failed ({0}/3), cleaning cache and retrying..." -f $i)
        Remove-DirectoryWithRetry -Path (Join-Path $script:FrontendDir "node_modules") -Label "frontend node_modules" -IgnoreFailure | Out-Null
        & npm cache verify > $null 2>&1
        Start-Sleep -Seconds 2
      }
    }
  } finally {
    Pop-Location
  }

  if (-not $frontendInstalled) {
    throw "npm install failed after retries"
  }
}

function Test-BackendImportReady {
  Push-Location $script:BackendDir
  try {
    $stderrFile = Join-Path $script:RunDir "backend-import-check.stderr.log"
    if (Test-Path -Path $stderrFile) {
      Remove-Item -Path $stderrFile -Force -ErrorAction SilentlyContinue
    }

    $previousErrorActionPreference = $ErrorActionPreference
    $exitCode = 1
    try {
      # Some Python deps print to stderr during import; suppress PowerShell native-command escalation.
      $ErrorActionPreference = "Continue"
      & $script:PythonExe -c "import app.main" 2> $stderrFile
      $exitCode = $LASTEXITCODE
    } catch {
      $exitCode = 1
    } finally {
      $ErrorActionPreference = $previousErrorActionPreference
    }

    $stderrText = ""
    if (Test-Path -Path $stderrFile) {
      $stderrText = Get-Content -Path $stderrFile -Raw -ErrorAction SilentlyContinue
      Remove-Item -Path $stderrFile -Force -ErrorAction SilentlyContinue
    }

    return [PSCustomObject]@{
      Ready = ($exitCode -eq 0)
      ExitCode = $exitCode
      Stderr = $stderrText
    }
  } finally {
    Pop-Location
  }
}

function Remove-DirectoryWithRetry {
  param(
    [string]$Path,
    [string]$Label,
    [int]$MaxAttempts = 3,
    [int]$DelaySeconds = 2,
    [switch]$IgnoreFailure
  )

  if (-not (Test-Path -Path $Path)) {
    return $true
  }

  for ($i = 1; $i -le $MaxAttempts; $i++) {
    try {
      Remove-Item -Path $Path -Recurse -Force -ErrorAction Stop
      Write-Host ("[Info] Removed {0}: {1}" -f $Label, $Path)
      return $true
    } catch {
      $message = $_.Exception.Message
      if ($i -lt $MaxAttempts) {
        Write-Host ("[Warn] Failed to remove {0} ({1}/{2}): {3}" -f $Label, $i, $MaxAttempts, $message)
        Start-Sleep -Seconds $DelaySeconds
        continue
      }

      if ($IgnoreFailure) {
        Write-Host ("[Warn] Skip removing {0} after {1} attempts: {2}" -f $Label, $MaxAttempts, $message)
        return $false
      }

      throw ("Failed to remove {0}: {1}" -f $Label, $message)
    }
  }

  return $false
}

function Start-BackendProcessSafely {
  $importCheck = Test-BackendImportReady
  if ($importCheck.Ready) {
    return Start-BackendProcess
  }

  $stderrText = [string]$importCheck.Stderr
  if ($stderrText -notmatch "failed to find libmagic") {
    $message = if ([string]::IsNullOrWhiteSpace($stderrText)) {
      "no stderr output"
    } else {
      $trimmed = $stderrText.Trim()
      if ($trimmed.Length -gt 400) {
        $trimmed.Substring(0, 400) + "..."
      } else {
        $trimmed
      }
    }
    throw ("Backend import check failed before startup (exit={0}): {1}" -f $importCheck.ExitCode, $message)
  }

  Write-Host "[Warn] Backend import check failed (likely missing libmagic on Windows)."
  Write-Host "[Warn] Starting backend with mocked magic module for local dev..."

  $bootstrap = @"
import importlib.machinery
import sys
from types import ModuleType
from pathlib import Path

backend_dir = Path.cwd()
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

if 'magic' not in sys.modules:
    fake = ModuleType('magic')
    fake.__spec__ = importlib.machinery.ModuleSpec('magic', loader=None)
    fake.from_file = lambda *args, **kwargs: 'application/octet-stream'
    fake.from_buffer = lambda *args, **kwargs: 'application/octet-stream'
    class _Magic:
        def from_file(self, *args, **kwargs):
            return 'application/octet-stream'
        def from_buffer(self, *args, **kwargs):
            return 'application/octet-stream'
    fake.Magic = _Magic
    sys.modules['magic'] = fake

import uvicorn
uvicorn.run('app.main:app', host='0.0.0.0', port=8000, reload=True)
"@

  $bootstrapPath = Join-Path $script:RunDir "backend-dev-bootstrap.py"
  $bootstrap | Set-Content -Path $bootstrapPath -Encoding UTF8

  $backend = Start-Process -FilePath $script:PythonExe `
    -ArgumentList @($bootstrapPath) `
    -WorkingDirectory $script:BackendDir `
    -PassThru

  if ($null -eq $backend) {
    throw "Failed to start backend process."
  }

  Write-Host ("[Info] Backend PID: {0}" -f $backend.Id)
  return $backend
}

function Rebuild-DevEnvironment {
  Write-Host "[BlackBox] Rebuilding development environment..."

  Assert-Prerequisites -AllowMissingVenv
  Ensure-DockerEngineReady

  Write-Step "Stopping existing services..."
  Stop-DevEnvironment

  Write-Step "Releasing development ports..."
  Force-ReleaseDevPorts

  Write-Step "Removing Docker volumes for clean DB/Redis state..."
  Invoke-DockerCompose -ComposeArgs @("down", "-v") -IgnoreFailure

  Write-Step "Deleting old backend virtual environment..."
  $venvDir = Join-Path $script:BackendDir ".venv"
  try {
    $venvPrefix = $venvDir.ToLowerInvariant()
    $venvProcesses = Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object {
      $exe = $_.ExecutablePath
      $cmd = $_.CommandLine
      (($null -ne $exe -and $exe.ToLowerInvariant().Contains($venvPrefix)) -or ($null -ne $cmd -and $cmd.ToLowerInvariant().Contains($venvPrefix)))
    }

    foreach ($proc in $venvProcesses) {
      $pid = [int]$proc.ProcessId
      if ($pid -eq $PID) {
        continue
      }
      Stop-ProcessTree -TargetPid $pid -Reason "venv-lock-cleanup"
    }
  } catch {
    Write-Host ("[Warn] Failed to cleanup venv lock processes: {0}" -f $_.Exception.Message)
  }

  Remove-DirectoryWithRetry -Path $venvDir -Label "backend virtual environment" -IgnoreFailure | Out-Null

  Write-Step "Deleting frontend node_modules..."
  $nodeModulesDir = Join-Path $script:FrontendDir "node_modules"
  Remove-DirectoryWithRetry -Path $nodeModulesDir -Label "frontend node_modules" -IgnoreFailure | Out-Null

  Write-Step "Recreating environment files..."
  if (Test-Path -Path $script:DevEnvTemplate) {
    Copy-Item -Path $script:DevEnvTemplate -Destination $script:DevEnvFile -Force
    Write-Host "[Info] Reset .env.dev from .env.dev.example"
  }
  Ensure-EnvironmentFiles

  Install-Dependencies

  Write-Step "Starting fresh development stack..."
  Start-DevEnvironment -DisableReuse
}

function Add-ProcessCandidate {
  param(
    [hashtable]$Map,
    [int]$TargetPid,
    [string]$Role,
    [string]$Reason,
    [string]$CommandLine
  )

  if ($TargetPid -le 0) {
    return
  }

  if (-not $Map.ContainsKey($TargetPid)) {
    $Map[$TargetPid] = [ordered]@{
      pid = $TargetPid
      role = "unknown"
      reasons = New-Object "System.Collections.Generic.List[string]"
      commandLine = $CommandLine
    }
  }

  $entry = $Map[$TargetPid]
  if (-not [string]::IsNullOrWhiteSpace($Role) -and $entry.role -eq "unknown") {
    $entry.role = $Role
  }
  if (-not [string]::IsNullOrWhiteSpace($Reason)) {
    [void]$entry.reasons.Add($Reason)
  }
  if ([string]::IsNullOrWhiteSpace([string]$entry.commandLine) -and -not [string]::IsNullOrWhiteSpace($CommandLine)) {
    $entry.commandLine = $CommandLine
  }
}

function Get-ListeningPidsByPort {
  param([int]$Port)

  $pids = New-Object "System.Collections.Generic.HashSet[int]"
  $netstatOutput = & netstat -ano -p tcp

  foreach ($line in $netstatOutput) {
    $trimmed = $line.Trim()
    if (-not $trimmed.StartsWith("TCP")) {
      continue
    }

    $parts = $trimmed -split "\s+"
    if ($parts.Count -lt 5) {
      continue
    }

    $localAddress = $parts[1]
    $state = $parts[3]
    $pidText = $parts[4]

    if ($localAddress -notmatch ":(\d+)$") {
      continue
    }

    if ([int]$Matches[1] -ne $Port) {
      continue
    }

    if ($state -notin @("LISTENING", "LISTEN", "侦听")) {
      continue
    }

    $pidValue = 0
    if ([int]::TryParse($pidText, [ref]$pidValue)) {
      [void]$pids.Add($pidValue)
    }
  }

  return @($pids | ForEach-Object { [int]$_ })
}

function Get-RepoOwnedDevProcesses {
  $map = @{}

  foreach ($port in @(3000, 8000)) {
    $listenerPids = Get-ListeningPidsByPort -Port $port
    foreach ($listenerPid in $listenerPids) {
      $role = if ($port -eq 8000) { "backend" } elseif ($port -eq 3000) { "frontend" } else { "" }
      Add-ProcessCandidate -Map $map -TargetPid ([int]$listenerPid) -Role $role -Reason ("port-" + $port) -CommandLine ""
    }
  }

  foreach ($trackedPid in (Get-StateFilePids)) {
    $running = Get-Process -Id ([int]$trackedPid) -ErrorAction SilentlyContinue
    if ($null -eq $running) {
      continue
    }
    Add-ProcessCandidate -Map $map -TargetPid ([int]$trackedPid) -Role "unknown" -Reason "state-file" -CommandLine ""
  }

  return @($map.Values)
}

function Get-StateFilePids {
  $state = Read-JsonFile -Path $script:StateFile
  $result = New-Object "System.Collections.Generic.List[int]"

  if ($null -eq $state) {
    return @($result)
  }

  foreach ($key in @("backend", "frontend", "worker", "scheduler")) {
    if (-not ($state.PSObject.Properties.Name -contains $key)) {
      continue
    }
    $entry = $state.$key
    if ($null -ne $entry -and $null -ne $entry.pid) {
      [void]$result.Add([int]$entry.pid)
    }
  }

  return @($result)
}

function Save-StateFile {
  param(
    [System.Diagnostics.Process]$BackendProcess,
    [System.Diagnostics.Process]$FrontendProcess,
    [System.Diagnostics.Process]$WorkerProcess,
    [System.Diagnostics.Process]$SchedulerProcess
  )

  Ensure-RunDirectory

  $timestamp = (Get-Date).ToString("o")
  $state = [ordered]@{
    version = 1
    root = $script:RootDirNormalized
    updatedAt = $timestamp
    backend = [ordered]@{
      pid = $BackendProcess.Id
      command = "uvicorn app.main:app --reload --host 0.0.0.0 --port 8000"
      startedAt = $timestamp
    }
    frontend = [ordered]@{
      pid = $FrontendProcess.Id
      command = "npm run dev"
      startedAt = $timestamp
    }
  }

  if ($null -ne $WorkerProcess) {
    $state["worker"] = [ordered]@{
      pid = $WorkerProcess.Id
      command = "taskiq worker app.taskiq_broker:broker"
      startedAt = $timestamp
    }
  }

  if ($null -ne $SchedulerProcess) {
    $state["scheduler"] = [ordered]@{
      pid = $SchedulerProcess.Id
      command = "taskiq scheduler app.taskiq_scheduler:scheduler"
      startedAt = $timestamp
    }
  }

  $state | ConvertTo-Json -Depth 5 | Set-Content -Path $script:StateFile -Encoding UTF8
}

function Remove-StateFile {
  if (Test-Path -Path $script:StateFile) {
    Remove-Item -Path $script:StateFile -Force -ErrorAction SilentlyContinue
  }
}

function Stop-ProcessTree {
  param(
    [int]$TargetPid,
    [string]$Reason
  )

  if ($TargetPid -le 0) {
    return
  }

  $exists = Get-Process -Id $TargetPid -ErrorAction SilentlyContinue
  if ($null -eq $exists) {
    return
  }

  # Use taskkill /T first to kill the entire process tree (parent + all children).
  # This is critical for uvicorn --reload which spawns child workers on the listening port.
  cmd /c "taskkill /PID $TargetPid /T /F >nul 2>nul"
  Start-Sleep -Milliseconds 250

  $afterStop = Get-Process -Id $TargetPid -ErrorAction SilentlyContinue
  if ($null -eq $afterStop) {
    Write-Host ("[Info] Stopped PID {0} ({1})" -f $TargetPid, $Reason)
    return
  }

  # Fallback to Stop-Process if taskkill did not remove the target
  Stop-Process -Id $TargetPid -Force -ErrorAction SilentlyContinue
  Start-Sleep -Milliseconds 250

  $stillRunning = Get-Process -Id $TargetPid -ErrorAction SilentlyContinue
  if ($null -eq $stillRunning) {
    Write-Host ("[Info] Stopped PID {0} ({1})" -f $TargetPid, $Reason)
  } else {
    Write-Host ("[Warn] Failed to stop PID {0} ({1})" -f $TargetPid, $Reason)
  }
}

function Clear-NextLockIfSafe {
  if (-not (Test-Path -Path $script:NextLockFile)) {
    return
  }

  $frontendProcesses = Get-RepoOwnedDevProcesses | Where-Object { $_.role -eq "frontend" }
  if (@($frontendProcesses).Count -eq 0) {
    Remove-Item -Path $script:NextLockFile -Force -ErrorAction SilentlyContinue
    Write-Host "[Info] Removed stale Next.js lock file."
  } else {
    Write-Host "[Info] Skip removing Next.js lock file because frontend process still exists."
  }
}

function Assert-DevPortsAvailable {
  foreach ($port in @(3000, 8000)) {
    $listenerPids = Get-ListeningPidsByPort -Port $port
    if (@($listenerPids).Count -gt 0) {
      $pidList = ($listenerPids | Sort-Object -Unique) -join ","
      throw ("Port {0} is still occupied by PID(s): {1}" -f $port, $pidList)
    }
  }
}

function Force-ReleaseDevPorts {
  param(
    [int]$MaxAttempts = 5,
    [int]$DelaySeconds = 1
  )

  for ($attempt = 1; $attempt -le $MaxAttempts; $attempt++) {
    $hadListeners = $false

    foreach ($port in @(3000, 8000)) {
      $listenerPids = @(Get-ListeningPidsByPort -Port $port)
      if ($listenerPids.Count -eq 0) {
        continue
      }

      $hadListeners = $true
      $pidList = ($listenerPids | Sort-Object -Unique) -join ","
      Write-Host ("[Warn] Rebuild will stop PID(s) on port {0}: {1}" -f $port, $pidList)

      foreach ($listenerPid in ($listenerPids | Sort-Object -Unique)) {
        Stop-ProcessTree -TargetPid ([int]$listenerPid) -Reason ("rebuild-port-" + $port)
      }
    }

    if (-not $hadListeners) {
      return
    }

    Start-Sleep -Seconds $DelaySeconds

    $remaining = @()
    foreach ($port in @(3000, 8000)) {
      $left = @(Get-ListeningPidsByPort -Port $port)
      if ($left.Count -gt 0) {
        $remaining += [PSCustomObject]@{
          port = $port
          pids = ($left | Sort-Object -Unique)
        }
      }
    }

    if ($remaining.Count -eq 0) {
      return
    }

    if ($attempt -lt $MaxAttempts) {
      $desc = ($remaining | ForEach-Object { "{0}:{1}" -f $_.port, (($_.pids -join ",")) }) -join " | "
      Write-Host ("[Warn] Ports still occupied after cleanup ({0}/{1}): {2}" -f $attempt, $MaxAttempts, $desc)
    }
  }

  Assert-DevPortsAvailable
}

function Stop-DevEnvironment {
  Write-Host "[BlackBox] Stopping development environment..."

  $pidReasons = @{}
  $trackedPids = Get-StateFilePids
  foreach ($trackedPid in $trackedPids) {
    $pidReasons[$trackedPid] = "state-file"
  }

  $matchedProcesses = Get-RepoOwnedDevProcesses
  foreach ($proc in $matchedProcesses) {
    $reason = "scan:" + (($proc.reasons | Select-Object -Unique) -join ",")
    $pidReasons[[int]$proc.pid] = $reason
  }

  if ($pidReasons.Count -eq 0) {
    Write-Host "[Info] No target backend/frontend process found."
  } else {
    foreach ($targetPid in ($pidReasons.Keys | Sort-Object -Unique)) {
      Stop-ProcessTree -TargetPid ([int]$targetPid) -Reason $pidReasons[$targetPid]
    }
  }

  $remaining = Get-RepoOwnedDevProcesses
  foreach ($proc in $remaining) {
    Write-Host ("[Warn] PID {0} still exists after stop attempt." -f $proc.pid)
  }

  if (Get-Command docker -ErrorAction SilentlyContinue) {
    if (Test-DockerEngineAvailable) {
      Write-Step "Stopping Docker infra..."
      Invoke-DockerCompose -ComposeArgs @("down") -IgnoreFailure
    } else {
      Write-Host "[Info] Docker engine not available, skip container shutdown."
    }
  } else {
    Write-Host "[Warn] Docker CLI not found, skip container shutdown."
  }

  Remove-StateFile
  Clear-NextLockIfSafe
  Write-Host "[Done] Development environment stopped."
}

function Wait-PostgresReady {
  for ($i = 1; $i -le 20; $i++) {
    & docker compose -f $script:ComposeFile exec -T postgres pg_isready -U blackbox > $null 2>&1
    if ($LASTEXITCODE -eq 0) {
      Write-Host "[Info] Postgres is ready."
      return
    }
    Write-Host ("[Wait] Postgres not ready, retrying {0}/20..." -f $i)
    Start-Sleep -Seconds 2
  }
  throw "Postgres did not become ready in time."
}

function Test-HttpReady {
  param(
    [string]$Url,
    [int]$TimeoutSec = 3
  )

  try {
    $response = Invoke-WebRequest -Uri $Url -Method Get -TimeoutSec $TimeoutSec -UseBasicParsing -MaximumRedirection 0 -ErrorAction Stop
    return [PSCustomObject]@{
      Ready = $true
      Message = ("HTTP " + [int]$response.StatusCode)
    }
  } catch {
    $webResponse = $null
    if ($null -ne $_.Exception -and $_.Exception.PSObject.Properties['Response']) {
      $webResponse = $_.Exception.Response
    }
    if ($null -ne $webResponse) {
      $status = 0
      try {
        $status = [int]$webResponse.StatusCode
      } catch {
        $status = 0
      }
      if ($status -gt 0) {
        return [PSCustomObject]@{
          Ready = $true
          Message = ("HTTP " + $status)
        }
      }
      return [PSCustomObject]@{
        Ready = $true
        Message = "HTTP response received"
      }
    }
    return [PSCustomObject]@{
      Ready = $false
      Message = $_.Exception.Message
    }
  }
}

function Wait-HttpReady {
  param(
    [string]$Name,
    [string]$Url,
    [int]$MaxAttempts = 20,
    [int]$DelaySeconds = 2
  )

  for ($i = 1; $i -le $MaxAttempts; $i++) {
    $check = Test-HttpReady -Url $Url
    if ($check.Ready) {
      Write-Host ("[Info] {0} ready: {1}" -f $Name, $check.Message)
      return
    }

    Write-Host ("[Wait] {0} not ready ({1}/{2}): {3}" -f $Name, $i, $MaxAttempts, $check.Message)
    Start-Sleep -Seconds $DelaySeconds
  }

  throw ("{0} health check failed: {1}" -f $Name, $Url)
}

function Start-BackendProcess {
  Write-Step "Starting backend process..."
  $backend = Start-Process -FilePath $script:PythonExe `
    -ArgumentList @("-m", "uvicorn", "app.main:app", "--reload", "--host", "0.0.0.0", "--port", "8000") `
    -WorkingDirectory $script:BackendDir `
    -PassThru

  if ($null -eq $backend) {
    throw "Failed to start backend process."
  }

  Write-Host ("[Info] Backend PID: {0}" -f $backend.Id)
  return $backend
}

function Start-FrontendProcess {
  Write-Step "Starting frontend process..."
  $npmCommand = Get-Command "npm.cmd" -ErrorAction SilentlyContinue
  if ($null -eq $npmCommand) {
    $npmCommand = Get-Command "npm" -ErrorAction SilentlyContinue
  }
  if ($null -eq $npmCommand) {
    throw "npm command not found."
  }

  $frontend = Start-Process -FilePath $npmCommand.Source `
    -ArgumentList @("run", "dev") `
    -WorkingDirectory $script:FrontendDir `
    -PassThru

  if ($null -eq $frontend) {
    throw "Failed to start frontend process."
  }

  Write-Host ("[Info] Frontend PID: {0}" -f $frontend.Id)
  return $frontend
}

function Start-DevEnvironment {
  param(
    [switch]$DisableReuse
  )

  Write-Host "[BlackBox] Starting development environment..."

  Assert-Prerequisites
  Ensure-EnvironmentFiles

  Write-Step "Stopping existing development environment..."
  Stop-DevEnvironment

  Write-Step "Checking Docker engine readiness..."
  Ensure-DockerEngineReady

  $reuseBackend = $false
  $reuseFrontend = $false

  $backendListeners = @(Get-ListeningPidsByPort -Port 8000)
  if ($backendListeners.Count -gt 0) {
    if ($DisableReuse) {
      $pidList = ($backendListeners | Sort-Object -Unique) -join ","
      throw ("Port 8000 is occupied by PID(s): {0}. Stop them and retry." -f $pidList)
    }

    $backendCheck = Test-HttpReady -Url "http://localhost:8000/docs"
    if (-not $backendCheck.Ready) {
      $pidList = ($backendListeners | Sort-Object -Unique) -join ","
      throw ("Port 8000 is occupied by PID(s): {0}, and health check failed: {1}" -f $pidList, $backendCheck.Message)
    }
    $reuseBackend = $true
    Write-Host ("[Info] Reusing existing backend listener on port 8000 ({0})." -f $backendCheck.Message)
  }

  $frontendListeners = @(Get-ListeningPidsByPort -Port 3000)
  if ($frontendListeners.Count -gt 0) {
    if ($DisableReuse) {
      $pidList = ($frontendListeners | Sort-Object -Unique) -join ","
      throw ("Port 3000 is occupied by PID(s): {0}. Stop them and retry." -f $pidList)
    }

    $frontendCheck = Test-HttpReady -Url "http://localhost:3000"
    if (-not $frontendCheck.Ready) {
      $pidList = ($frontendListeners | Sort-Object -Unique) -join ","
      throw ("Port 3000 is occupied by PID(s): {0}, and health check failed: {1}" -f $pidList, $frontendCheck.Message)
    }
    $reuseFrontend = $true
    Write-Host ("[Info] Reusing existing frontend listener on port 3000 ({0})." -f $frontendCheck.Message)
  }

  Write-Step "Starting Docker infra (Postgres + Redis)..."
  Invoke-DockerCompose -ComposeArgs @("up", "-d")

  Write-Step "Waiting for Postgres to be ready..."
  Wait-PostgresReady

  Write-Step "Running database migrations..."
  Push-Location $script:BackendDir
  try {
    & $script:PythonExe -m alembic upgrade head
    if ($LASTEXITCODE -ne 0) {
      throw ("Migration failed with code " + $LASTEXITCODE)
    }
  } finally {
    Pop-Location
  }

  Clear-NextLockIfSafe

  $backendProcess = $null
  $frontendProcess = $null
  $workerProcess = $null
  $schedulerProcess = $null

  try {
    if (-not $reuseBackend) {
      $backendProcess = Start-BackendProcessSafely
      Start-Sleep -Seconds 1
    } else {
      Write-Host "[Info] Backend startup skipped because an existing healthy listener is reused."
    }

    Write-Step "Starting TaskIQ worker..."
    $workerProcess = Start-Process -FilePath $script:PythonExe `
      -ArgumentList @("-m", "taskiq", "worker", "app.taskiq_broker:broker") `
      -WorkingDirectory $script:BackendDir `
      -PassThru

    if ($null -eq $workerProcess) {
      throw "Failed to start TaskIQ worker process."
    }
    Write-Host ("[Info] TaskIQ Worker PID: {0}" -f $workerProcess.Id)

    Write-Step "Starting TaskIQ scheduler..."
    $schedulerProcess = Start-Process -FilePath $script:PythonExe `
      -ArgumentList @("-m", "taskiq", "scheduler", "app.taskiq_scheduler:scheduler") `
      -WorkingDirectory $script:BackendDir `
      -PassThru

    if ($null -eq $schedulerProcess) {
      throw "Failed to start TaskIQ scheduler process."
    }
    Write-Host ("[Info] TaskIQ Scheduler PID: {0}" -f $schedulerProcess.Id)

    if (-not $reuseFrontend) {
      $frontendProcess = Start-FrontendProcess
    } else {
      Write-Host "[Info] Frontend startup skipped because an existing healthy listener is reused."
    }

    if ($null -ne $backendProcess -and $null -ne $frontendProcess) {
      Save-StateFile `
        -BackendProcess $backendProcess `
        -FrontendProcess $frontendProcess `
        -WorkerProcess $workerProcess `
        -SchedulerProcess $schedulerProcess
    } else {
      Remove-StateFile
      Write-Host "[Info] State file skipped because one or more services were reused."
    }

    Write-Step "Running health checks..."
    Wait-HttpReady -Name "Backend" -Url "http://localhost:8000/docs" -MaxAttempts 20 -DelaySeconds 2
    Wait-HttpReady -Name "Frontend" -Url "http://localhost:3000" -MaxAttempts 30 -DelaySeconds 2

    Write-Host "[Done] Development environment started."
    Write-Host "  Backend:  http://localhost:8000"
    Write-Host "  Frontend: http://localhost:3000"
    Write-Host "[Tip] Use action Stop to stop everything."
  } catch {
    Write-Host ("[Error] Startup failed: {0}" -f $_.Exception.Message)
    Write-Step "Rolling back partial startup..."
    Stop-DevEnvironment
    throw
  }
}

function Show-Status {
  Write-Host "[BlackBox] Development environment status"

  $state = Read-JsonFile -Path $script:StateFile
  if ($null -eq $state) {
    Write-Host "[Info] State file: not found."
  } else {
    Write-Host ("[Info] State file updatedAt: {0}" -f $state.updatedAt)
    foreach ($key in @("backend", "frontend", "worker", "scheduler")) {
      if (-not ($state.PSObject.Properties.Name -contains $key)) {
        continue
      }
      $entry = $state.$key
      if ($null -ne $entry -and $null -ne $entry.pid) {
        $running = Get-Process -Id ([int]$entry.pid) -ErrorAction SilentlyContinue
        $status = if ($null -ne $running) { "running" } else { "not-running" }
        Write-Host ("[Info] {0}: pid={1}, status={2}" -f $key, $entry.pid, $status)
      }
    }
  }

  $matchedProcesses = Get-RepoOwnedDevProcesses
  if (@($matchedProcesses).Count -eq 0) {
    Write-Host "[Info] Target dev processes: none."
  } else {
    Write-Host "[Info] Target dev processes:"
    foreach ($proc in ($matchedProcesses | Sort-Object pid)) {
      $reasons = ($proc.reasons | Select-Object -Unique) -join ","
      Write-Host ("  - pid={0}, role={1}, reason={2}" -f $proc.pid, $proc.role, $reasons)
    }
  }

  foreach ($port in @(3000, 8000)) {
    $listenerPids = Get-ListeningPidsByPort -Port $port
    if (@($listenerPids).Count -eq 0) {
      Write-Host ("[Info] Port {0}: not listening." -f $port)
      continue
    }

    foreach ($listenerPid in $listenerPids) {
      $ownerProcess = Get-Process -Id ([int]$listenerPid) -ErrorAction SilentlyContinue
      $name = if ($null -ne $ownerProcess) { $ownerProcess.ProcessName } else { "unknown" }
      Write-Host ("[Info] Port {0}: pid={1}, process={2}" -f $port, $listenerPid, $name)
    }
  }

  if (Get-Command docker -ErrorAction SilentlyContinue) {
    if (Test-DockerEngineAvailable) {
      Write-Host "[Info] Docker compose services:"
      Invoke-DockerCompose -ComposeArgs @("ps") -IgnoreFailure
    } else {
      Write-Host "[Info] Docker engine is unavailable (Docker Desktop may be stopped)."
    }
  }
}

function Invoke-Doctor {
  Write-Host "[BlackBox] Development environment diagnostics"

  $issues = New-Object "System.Collections.Generic.List[string]"

  $checks = @(
    [PSCustomObject]@{
      Name = "docker"
      Label = "Docker CLI"
      Probe = { Get-Command docker -ErrorAction SilentlyContinue }
    },
    [PSCustomObject]@{
      Name = "docker_compose"
      Label = "Docker Compose"
      Probe = {
        if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
          return $null
        }
        & docker compose version > $null 2>&1
        if ($LASTEXITCODE -eq 0) { return $true }
        return $null
      }
    },
    [PSCustomObject]@{
      Name = "python"
      Label = "Python"
      Probe = { Get-Command python -ErrorAction SilentlyContinue }
    },
    [PSCustomObject]@{
      Name = "npm"
      Label = "npm"
      Probe = { Get-Command npm -ErrorAction SilentlyContinue }
    },
    [PSCustomObject]@{
      Name = "backend_venv"
      Label = "Backend venv python"
      Probe = { if (Test-Path -Path $script:PythonExe) { return $true }; return $null }
    },
    [PSCustomObject]@{
      Name = "compose_file"
      Label = "docker-compose.dev.yml"
      Probe = { if (Test-Path -Path $script:ComposeFile) { return $true }; return $null }
    },
    [PSCustomObject]@{
      Name = "backend_alembic"
      Label = "backend/alembic.ini"
      Probe = { if (Test-Path -Path (Join-Path $script:BackendDir "alembic.ini")) { return $true }; return $null }
    },
    [PSCustomObject]@{
      Name = "frontend_package"
      Label = "frontend/package.json"
      Probe = { if (Test-Path -Path (Join-Path $script:FrontendDir "package.json")) { return $true }; return $null }
    },
    [PSCustomObject]@{
      Name = "dev_env"
      Label = ".env.dev"
      Probe = { if (Test-Path -Path $script:DevEnvFile) { return $true }; return $null }
    },
    [PSCustomObject]@{
      Name = "backend_env"
      Label = "backend/.env"
      Probe = { if (Test-Path -Path $script:BackendEnvFile) { return $true }; return $null }
    }
  )

  foreach ($check in $checks) {
    $ok = $false
    try {
      $result = & $check.Probe
      $ok = ($null -ne $result -and $result -ne $false)
    } catch {
      $ok = $false
    }

    if ($ok) {
      Write-Host ("[OK]   {0}" -f $check.Label)
    } else {
      Write-Host ("[FAIL] {0}" -f $check.Label)
      [void]$issues.Add($check.Name)
    }
  }

  if (-not (Test-Path -Path $script:DevEnvFile) -and (Test-Path -Path $script:DevEnvTemplate)) {
    Write-Host "[Hint] Missing .env.dev. You can run Rebuild or copy .env.dev.example -> .env.dev"
  }

  if (Test-Path -Path $script:DevEnvFile) {
    $devEnvRaw = Get-Content -Path $script:DevEnvFile -Raw -ErrorAction SilentlyContinue
    if ([string]::IsNullOrWhiteSpace($devEnvRaw)) {
      Write-Host "[Warn] .env.dev is empty."
      [void]$issues.Add("dev_env_empty")
    } elseif ($devEnvRaw -notmatch "(?m)^\s*ENCRYPTION_KEY\s*=") {
      Write-Host "[Warn] ENCRYPTION_KEY not found in .env.dev"
      [void]$issues.Add("encryption_key_missing")
    }
  }

  if (Test-Path -Path $script:StateFile) {
    Write-Host ("[Info] State file: {0}" -f $script:StateFile)
  } else {
    Write-Host "[Info] State file: not found"
  }

  foreach ($port in @(3000, 8000, 5432, 6379)) {
    $listenerPids = @(Get-ListeningPidsByPort -Port $port)
    if ($listenerPids.Count -eq 0) {
      Write-Host ("[Info] Port {0}: not listening" -f $port)
      continue
    }

    foreach ($listenerPid in ($listenerPids | Sort-Object -Unique)) {
      $ownerProcess = Get-Process -Id ([int]$listenerPid) -ErrorAction SilentlyContinue
      $name = if ($null -ne $ownerProcess) { $ownerProcess.ProcessName } else { "unknown" }
      Write-Host ("[Info] Port {0}: pid={1}, process={2}" -f $port, $listenerPid, $name)
    }
  }

  if (Get-Command docker -ErrorAction SilentlyContinue) {
    if (Test-DockerEngineAvailable) {
      Write-Host "[Info] Docker compose services:"
      Invoke-DockerCompose -ComposeArgs @("ps") -IgnoreFailure
    } else {
      Write-Host "[Info] Docker engine is unavailable (Docker Desktop may be stopped)."
      [void]$issues.Add("docker_engine")
    }
  }

  if ($issues.Count -eq 0) {
    Write-Host "[Done] Doctor check passed."
    return
  }

  $distinctIssues = @($issues | Select-Object -Unique)
  Write-Host ("[Warn] Doctor found {0} issue(s): {1}" -f $distinctIssues.Count, ($distinctIssues -join ", "))
}

try {
  Enter-OrchestratorLock

  switch ($Action) {
    "Start" { Start-DevEnvironment }
    "Stop" { Stop-DevEnvironment }
    "Status" { Show-Status }
    "Rebuild" { Rebuild-DevEnvironment }
    "Doctor" { Invoke-Doctor }
    default { throw ("Unsupported action: " + $Action) }
  }

  exit 0
} catch {
  Write-Host ("[Error] {0}" -f $_.Exception.Message)
  exit 1
} finally {
  Exit-OrchestratorLock
}
