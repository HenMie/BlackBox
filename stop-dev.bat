@echo off
setlocal EnableExtensions

REM Usage:
REM   stop-dev.bat
REM
REM What it does:
REM   - Delegates stop logic to scripts\dev-orchestrator.ps1

set "ROOT_DIR=%~dp0"
set "ORCHESTRATOR=%ROOT_DIR%scripts\dev-orchestrator.ps1"

if not exist "%ORCHESTRATOR%" (
  echo [Error] Missing orchestrator script: "%ORCHESTRATOR%"
  exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -File "%ORCHESTRATOR%" Stop
exit /b %ERRORLEVEL%
