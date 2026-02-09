@echo off
setlocal EnableExtensions EnableDelayedExpansion

REM Usage:
REM   start-dev.bat
REM
REM What it does:
REM   - Stops any previously started BlackBox dev environment
REM   - Starts Docker infra (Postgres + Redis)
REM   - Waits for Postgres readiness and runs Alembic migrations
REM   - Launches backend and frontend in separate windows

set "ROOT_DIR=%~dp0"
set "COMPOSE_FILE=%ROOT_DIR%docker-compose.dev.yml"
set "STOP_SCRIPT=%ROOT_DIR%stop-dev.bat"
set "PYTHON_EXE=%ROOT_DIR%backend\.venv\Scripts\python.exe"
set "FRONTEND_DIR=%ROOT_DIR%frontend"
set "BACKEND_DIR=%ROOT_DIR%backend"
set "LOCK_FILE=%TEMP%\blackbox-dev-start.lock"

if exist "%LOCK_FILE%" (
  echo [Error] Another start-dev is running. If this is stale, remove: "%LOCK_FILE%"
  exit /b 1
)

echo %DATE% %TIME% > "%LOCK_FILE%"

echo [BlackBox] Starting development environment...

if not exist "%COMPOSE_FILE%" (
  echo [Error] Missing docker-compose.dev.yml: "%COMPOSE_FILE%"
  del /q "%LOCK_FILE%" >nul 2>nul
  exit /b 1
)

where docker >nul 2>nul
if errorlevel 1 (
  echo [Error] Docker CLI not found. Please install Docker Desktop and ensure docker is in PATH.
  del /q "%LOCK_FILE%" >nul 2>nul
  exit /b 1
)

docker compose version >nul 2>nul
if errorlevel 1 (
  echo [Error] docker compose is unavailable. Please enable Docker Compose v2.
  del /q "%LOCK_FILE%" >nul 2>nul
  exit /b 1
)

where npm >nul 2>nul
if errorlevel 1 (
  echo [Error] npm not found. Please install Node.js 20+.
  del /q "%LOCK_FILE%" >nul 2>nul
  exit /b 1
)

if not exist "%STOP_SCRIPT%" (
  echo [Error] Missing stop-dev.bat: "%STOP_SCRIPT%"
  del /q "%LOCK_FILE%" >nul 2>nul
  exit /b 1
)

if not exist "%PYTHON_EXE%" (
  echo [Error] Missing backend virtual environment python: "%PYTHON_EXE%"
  echo [Hint] Run setup first, for example: python -m venv backend\.venv ^&^& backend\.venv\Scripts\pip install -r backend\requirements.txt
  del /q "%LOCK_FILE%" >nul 2>nul
  exit /b 1
)

if not exist "%FRONTEND_DIR%\package.json" (
  echo [Error] Missing frontend/package.json.
  del /q "%LOCK_FILE%" >nul 2>nul
  exit /b 1
)

if not exist "%BACKEND_DIR%\alembic.ini" (
  echo [Error] Missing backend/alembic.ini.
  del /q "%LOCK_FILE%" >nul 2>nul
  exit /b 1
)

echo [Step] Stopping existing development environment...
call "%STOP_SCRIPT%"
if errorlevel 1 (
  echo [Warn] stop-dev returned a non-zero code. Continue startup.
)

echo [Step] Starting Docker infra (Postgres + Redis)...
docker compose -f "%COMPOSE_FILE%" up -d
if errorlevel 1 (
  echo [Error] Failed to start Docker infra.
  del /q "%LOCK_FILE%" >nul 2>nul
  exit /b 1
)

echo [Step] Waiting for Postgres to be ready...
set "PG_READY="
for /L %%i in (1,1,20) do (
  docker compose -f "%COMPOSE_FILE%" exec -T postgres pg_isready -U blackbox >nul 2>nul
  if not errorlevel 1 (
    set "PG_READY=1"
    goto :pg_ready
  )
  echo   Postgres not ready, retrying %%i/20...
  timeout /t 2 /nobreak >nul
)

:pg_ready
if not defined PG_READY (
  echo [Error] Postgres did not become ready in time.
  del /q "%LOCK_FILE%" >nul 2>nul
  exit /b 1
)

echo [Step] Running database migrations...
pushd "%BACKEND_DIR%" >nul
"%PYTHON_EXE%" -m alembic upgrade head
set "MIGRATE_CODE=%ERRORLEVEL%"
popd >nul
if not "%MIGRATE_CODE%"=="0" (
  echo [Error] Migration failed.
  del /q "%LOCK_FILE%" >nul 2>nul
  exit /b 1
)

echo [Step] Launching backend and frontend in separate windows...
start "BlackBox Backend" cmd /k cd /d "%BACKEND_DIR%" ^& "%PYTHON_EXE%" -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
start "BlackBox Frontend" cmd /k cd /d "%FRONTEND_DIR%" ^& npm run dev

echo [Done] Development environment started.
echo   Backend:  http://localhost:8000
echo   Frontend: http://localhost:3000
echo [Tip] Run stop-dev.bat to stop everything.

del /q "%LOCK_FILE%" >nul 2>nul
exit /b 0
