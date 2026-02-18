# BlackBox

AI companion with long-term memory — a full-stack web application combining RAG-powered structured memory, multi-LLM gateway, streaming chat with branching, sticker system, prompt template engine, and social features (diary/moments).

## Features

- **Multi-LLM Gateway** — OpenAI, DeepSeek, Gemini, Claude, NovelAI adapters with per-task routing
- **Structured Memory** — 6-table memory system with CAS conflict resolution and audit logging
- **RAG Pipeline** — pgvector-powered semantic retrieval with importance scoring and rolling compression
- **Streaming Chat** — SSE-based real-time streaming with conversation branching and message regeneration
- **Sticker System** — Custom sticker packs with AI auto-matching via `[sticker:keyword]` markers
- **Prompt Engine** — Drag-and-drop template editor with `{{namespace.key}}` variable injection and token budget trimming
- **AI Diary** — Scheduled diary generation from conversation context
- **AI Moments** — Social feed with AI-generated posts, likes, and comments
- **Image Generation** — NovelAI and Gemini image generation integrated into chat flow
- **Token Tracking** — Per-request usage ledger with daily aggregation and history charts

## Architecture

```
┌──────────────┐     ┌──────────────┐
│   Frontend   │────▶│   Backend    │
│  Next.js 16  │ API │  FastAPI     │
│  React 19    │ SSE │  Python 3.12 │
│  Tailwind 4  │     │  SQLAlchemy  │
└──────────────┘     └──────┬───────┘
                            │
                    ┌───────┴───────┐
                    │               │
              ┌─────┴─────┐  ┌─────┴─────┐
              │ PostgreSQL │  │   Redis   │
              │  pgvector  │  │  7-alpine │
              └────────────┘  └───────────┘
```

| Layer | Stack |
|-------|-------|
| Frontend | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS 4, Zustand, shadcn/ui |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2.0 (async), Pydantic v2 |
| Database | PostgreSQL 16 + pgvector extension |
| Cache | Redis 7 (token blacklist, task queue) |
| Auth | JWT (HS256) with access/refresh token rotation |

## Quick Start

### Prerequisites

- [Docker](https://docs.docker.com/get-docker/) and Docker Compose v2+
- (For local dev) Python 3.12+, Node.js 20+

### Production Deployment (Docker Compose)

```bash
# 1. Clone the repository
git clone <repo-url> blackbox && cd blackbox

# 2. Create environment file
cp .env.example .env

# 3. Edit .env — set at minimum:
#    - SECRET_KEY (random 64-char string)
#    - POSTGRES_PASSWORD (strong password)
#    - ENCRYPTION_KEY (generate with command in .env.example)

# 4. Start all services
docker compose up -d --build

# 5. Verify
docker compose ps          # all services should be "healthy"
curl http://localhost:8000/health   # → {"status":"ok"}
```

The app will be available at:
- **Frontend**: http://localhost:3000
- **Backend API**: http://localhost:8000
- **API Docs**: http://localhost:8000/docs

### Local Development

```bash
# 1. Start infrastructure (PostgreSQL + Redis only)
docker compose -f docker-compose.dev.yml up -d

# 2. Backend
cd backend
python -m venv .venv
.venv/Scripts/activate          # Windows
# source .venv/bin/activate     # Linux/macOS
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000

# 3. Frontend (in another terminal)
cd frontend
npm install
npm run dev
```

Frontend runs at http://localhost:3000 and proxies `/api/*` to the backend.

### Environment File Strategy (Development)

Use a two-layer source of truth for local development:

- `.env.dev` — committed team template (non-sensitive defaults)
- `.env.local` — local-only overrides for sensitive values (gitignored)

Runtime `.env` is a generated working copy from `.env.dev` (used by backend/dev scripts).
Do not put provider URLs/keys in committed files. Keep them in `.env.local` or machine env vars.

Recommended setup:

```bash
cp .env.dev .env
cp .env.local.example .env.local
```

For E2E image-generation flow, set these in `.env.local`:

- `E2E_LLM_BASE_URL`
- `E2E_LLM_API_KEY`
- `E2E_NOVELAI_API_KEY`

`e2e/playwright.config.ts` auto-loads `.env.local` and only fills missing `process.env` keys.

### Windows Dev Scripts

For Windows users, use the PowerShell orchestrator directly:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/dev-orchestrator.ps1 Start
```

Recommended flow on Windows (without `make`):

```powershell
# 1) Diagnose environment
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/dev-orchestrator.ps1 Doctor

# 2) Full clean rebuild (infra + deps + migrations + backend + frontend)
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/dev-orchestrator.ps1 Rebuild
```

- Uses a unified PowerShell orchestrator (`scripts/dev-orchestrator.ps1`)
- Stops existing dev processes tracked by state file and target ports (3000/8000)
- Starts Docker infra (`postgres` + `redis`) using `docker-compose.dev.yml`
- Waits for Postgres readiness and runs Alembic migrations
- Starts backend/frontend and runs health checks
- Automatically rolls back (stop + cleanup) if startup fails

Available actions:
- `Start`: Start development environment
- `Stop`: Stop development environment
- `Status`: Show current runtime status
- `Rebuild`: Clean rebuild and restart everything
- `Doctor`: Diagnose prerequisites, env files, ports, and docker service health

Stop everything with:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/dev-orchestrator.ps1 Stop
```

Check runtime status with:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/dev-orchestrator.ps1 Status
```

Notes:
- Ensure Docker Desktop is running
- Ensure Node.js (`npm`) is available in PATH
- Ensure backend venv exists at `backend/.venv/Scripts/python.exe`

## Environment Variables

| Variable | Default | Required | Description |
|----------|---------|----------|-------------|
| `DATABASE_URL` | `postgresql+asyncpg://blackbox:blackbox@postgres:5432/blackbox` | Yes | PostgreSQL connection string |
| `REDIS_URL` | `redis://redis:6379/0` | Yes | Redis connection string |
| `SECRET_KEY` | `change-me-in-production` | **Yes** | JWT signing key (use a random 64-char string) |
| `POSTGRES_DB` | `blackbox` | No | PostgreSQL database name |
| `POSTGRES_USER` | `blackbox` | No | PostgreSQL user |
| `POSTGRES_PASSWORD` | `blackbox` | **Yes** | PostgreSQL password (change in production) |
| `STORAGE_PATH` | `/app/storage` | No | File storage root path |
| `CORS_ORIGINS` | `["http://localhost:3000"]` | No | Allowed CORS origins (JSON array) |
| `ENCRYPTION_KEY` | _(empty)_ | **Yes** | Base64-encoded 32-byte key for API key encryption |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | No | Backend URL (baked into frontend at build time) |
| `BACKEND_PORT` | `8000` | No | Host port for backend |
| `FRONTEND_PORT` | `3000` | No | Host port for frontend |
| `JWT_ACCESS_TTL_MINUTES` | `15` | No | Access token lifetime |
| `JWT_REFRESH_TTL_DAYS` | `7` | No | Refresh token lifetime |

Generate an encryption key:
```bash
python -c "import base64,os; print(base64.b64encode(os.urandom(32)).decode())"
```

## API Overview

All API routes are prefixed with `/api/v1/`. Authentication uses `Authorization: Bearer <token>`.

| Domain | Prefix | Key Operations |
|--------|--------|----------------|
| Auth | `/auth` | register, login, refresh |
| Characters | `/characters` | CRUD, memory toggles |
| Conversations | `/conversations` | CRUD, messages (SSE streaming), branches, regenerate, edit |
| Memory | `/memory` | CRUD by table type, AI CAS update, visibility config |
| Media | `/media` | upload, list, serve, delete |
| Stickers | `/stickers` | packs CRUD, stickers CRUD, search, keyword match |
| Providers | `/providers/credentials` | CRUD, validate API keys |
| Model Config | `/settings/models` | per-task-type model assignment |
| Prompts | `/prompts` | templates CRUD, blocks CRUD, reorder, render preview |
| Diary | `/diary` | list, get by date, generate |
| Moments | `/moments` | feed, generate, like, comment |
| Token Usage | `/usage/tokens` | history, summary |
| Backup | `/data` | export, import, backup list |

Interactive API documentation is available at `/docs` (Swagger UI) when the backend is running.

## Project Structure

```
blackbox/
├── backend/                  # Python FastAPI backend
│   ├── app/
│   │   ├── main.py           # App entry point
│   │   ├── config.py         # Settings (pydantic-settings)
│   │   ├── models/           # SQLAlchemy ORM models
│   │   ├── schemas/          # Pydantic request/response schemas
│   │   ├── routers/          # API route handlers
│   │   ├── services/         # Business logic
│   │   │   ├── llm/          # Multi-provider LLM adapters
│   │   │   └── rag/          # RAG pipeline (chunker, embedding, retriever)
│   │   └── deps.py           # FastAPI dependencies
│   ├── alembic/              # Database migrations
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/                 # Next.js 16 frontend
│   ├── src/
│   │   ├── app/              # App Router pages
│   │   ├── components/       # React components
│   │   ├── hooks/            # Custom data hooks
│   │   ├── stores/           # Zustand state stores
│   │   └── lib/              # Utilities (api, auth, sse)
│   ├── package.json
│   └── Dockerfile
├── tests/                    # Integration & performance tests
│   ├── e2e_smoke_test.py     # End-to-end smoke test
│   └── perf_benchmark.py     # Performance benchmarks
├── docker-compose.yml        # Production deployment
├── docker-compose.dev.yml    # Development (infra only)
├── .env.example              # Environment template
└── openspec/                 # Design specifications
```

## Testing

### End-to-End Smoke Test

Validates the full integration flow: register → character → chat → memory → diary → moments.

```bash
# Ensure backend is running, then:
cd backend && .venv/Scripts/activate
python ../tests/e2e_smoke_test.py --base-url http://localhost:8000

# Skip LLM-dependent tests (chat, diary/moment generation):
python ../tests/e2e_smoke_test.py --skip-llm
```

### Performance Benchmark

Measures API latency against SLA targets.

```bash
python ../tests/perf_benchmark.py --base-url http://localhost:8000 --iterations 10

# Skip SSE benchmarks:
python ../tests/perf_benchmark.py --skip-llm
```

| Metric | Target | Method |
|--------|--------|--------|
| RAG retrieval latency | < 200ms | API memory read (p95) |
| SSE first byte | < 500ms | Streaming chat TTFB (p95) |
| Frontend LCP | < 2s | HTTP page load + Lighthouse |

## Database Migrations

Migrations are managed with Alembic and run automatically on container startup.

```bash
# Manual migration (development)
cd backend
alembic upgrade head        # Apply all pending migrations
alembic downgrade -1        # Rollback last migration
alembic revision -m "desc"  # Create new migration
```

## LLM Provider Setup

1. Navigate to **Settings** in the web UI
2. Add your API key for a provider (OpenAI, DeepSeek, Gemini, Claude, or NovelAI)
3. Assign models to task types (main_chat, embedding, image_generation, etc.)
4. Start chatting

API keys are encrypted at rest with AES-256-GCM.

## License

This project is proprietary software.
