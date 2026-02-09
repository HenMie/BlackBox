# Change: Local Development Environment Configuration

## Context

Currently the only way to run BlackBox is via `docker compose up`, which builds all 4 services (postgres, redis, backend, frontend) from scratch. This is slow for development iteration because:

- Every backend code change requires rebuilding the Docker image
- No hot-reload for backend (uvicorn runs inside container without `--reload`)
- Frontend `next dev` hot-reload is lost inside Docker (production build mode)
- `docker compose up` takes 30-60s on cold start, even for a one-line change

Developers need to run **backend and frontend locally** on the host for fast iteration, hot-reload, and debugger attachment — while still using Docker only for infrastructure (PostgreSQL+pgvector, Redis).

## Requirements

### R1: Separate Docker Compose for infrastructure-only

- **File**: `docker-compose.dev.yml` containing only `postgres` (pgvector/pgvector:pg16) and `redis` (redis:7-alpine)
- **Constraint**: Must use same image versions as production `docker-compose.yml`
- **Constraint**: Ports must map to localhost (5432, 6379) with env var overrides
- **Constraint**: Use project name `blackbox-dev` to isolate volumes from production compose
- **Scenario**: `docker compose -f docker-compose.dev.yml up -d` starts only DB + cache

### R2: Development environment variables template (backend)

- **File**: `.env.dev` template with localhost-adjusted connection strings
- **Constraint**: `DATABASE_URL=postgresql+asyncpg://blackbox:blackbox@localhost:5432/blackbox`
- **Constraint**: `REDIS_URL=redis://localhost:6379/0`
- **Constraint**: `STORAGE_PATH=./storage`
- **Constraint**: `DEBUG=true`
- **Scenario**: Copy `.env.dev` to `.env`, run backend — it connects to Docker-hosted Postgres on localhost

### R3: Frontend environment and API proxy

- **File**: `frontend/.env.local` with `NEXT_PUBLIC_API_URL=http://localhost:3000/api` (proxied)
- **File**: `frontend/next.config.ts` add rewrites: `/api/:path*` → `http://localhost:8000/:path*`
- **Constraint**: Proxy eliminates CORS preflight and unifies cookie domain for future auth
- **Constraint**: `output: "standalone"` must remain for production Docker build
- **Scenario**: Frontend calls `/api/health` → proxied to `localhost:8000/health`

### R4: Backend hot-reload dev mode

- **Constraint**: Use `backend/.venv/Scripts/python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000`
- **Constraint**: Run from `backend/` directory (required for `app.*` imports and `alembic.ini`)
- **Constraint**: Directly invoke venv python, no `source activate` (cross-platform reliability)
- **Scenario**: Edit a Python file → uvicorn auto-restarts within 1-2 seconds

### R5: Makefile for dev workflow orchestration

- **File**: `Makefile` at project root
- **Targets**:
  - `help`: Show available targets with descriptions (default target)
  - `dev-infra`: Start Docker infra services (`docker compose -f docker-compose.dev.yml up -d`)
  - `dev-infra-down`: Stop Docker infra services
  - `dev-infra-reset`: Stop infra and delete volumes (`down -v`)
  - `dev-backend`: Run backend with hot-reload from `backend/` dir
  - `dev-frontend`: Run frontend with `npm run dev` from `frontend/` dir
  - `dev-setup`: First-time setup (create venv, pip install, npm install, copy env files, mkdir storage)
  - `dev-migrate`: Wait for Postgres ready, then `alembic upgrade head`
  - `dev`: `dev-infra` + wait for DB ready + `dev-migrate` + launch backend & frontend
- **Constraint**: Must work in Git Bash on Windows
- **Constraint**: Use `VENV_PY` variable pointing to venv python, detect OS for path
- **Constraint**: Document `make` installation for Windows in help output
- **Scenario**: New developer runs `make dev-setup && make dev` to get full stack running

### R6: Keep production docker-compose.yml unchanged

- **Constraint**: `docker-compose.yml` must not be modified
- **Constraint**: All dev-specific config is additive (new files only, except .gitignore and next.config.ts)

## Success Criteria

1. `docker compose -f docker-compose.dev.yml up -d` starts Postgres+Redis, nothing else
2. Backend connects to localhost Postgres and Redis when using `.env.dev` values
3. Backend auto-reloads on Python file changes (uvicorn --reload)
4. Frontend `next dev` proxies `/api/*` to local backend at `localhost:8000`
5. `make dev-setup` installs all dependencies from scratch
6. `make dev` brings up the full development stack
7. Original `docker-compose.yml` is not modified

## Files to Create/Modify

| File | Action | Purpose |
|---|---|---|
| `docker-compose.dev.yml` | CREATE | Infrastructure-only Docker Compose |
| `.env.dev` | CREATE | Backend dev environment variable template |
| `frontend/.env.local` | CREATE | Frontend dev environment variables |
| `frontend/next.config.ts` | MODIFY | Add API rewrites proxy for dev |
| `Makefile` | CREATE | Dev workflow automation |
| `.gitignore` | MODIFY | Add `!.env.dev` exception |

## Dependencies

- Python 3.12+ installed on host
- Node.js 20+ installed on host
- Docker + Docker Compose for infrastructure services
- GNU Make (Windows: install via `choco install make` or `scoop install make`)
- Git Bash (Windows) or standard shell (macOS/Linux)

## Risks

| Risk | Mitigation |
|---|---|
| pgvector extension not available on host PostgreSQL | Use Docker PostgreSQL only — never run Postgres locally |
| Windows `make` not available by default | Document installation in Makefile help; commands also listed in comments |
| `asyncpg` may need C compiler on Windows | Recommend Python 3.12 x64 official; document MSVC Build Tools fallback |
| Volume name collision between dev and prod compose | Use `name: blackbox-dev` project name in dev compose |
| `.env` vs `.env.dev` confusion | `dev-setup` only copies if `.env` doesn't exist; display warning |
| Port conflict with existing local services | All ports configurable via env vars in `.env.dev` |
| First-run DB not ready for migration | `dev-migrate` waits for `pg_isready` before running alembic |
