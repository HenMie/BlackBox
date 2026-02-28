# BlackBox

[中文](README.md)

BlackBox is an AI companion platform for long-running conversations,
combining a multi-provider LLM gateway, structured memory, RAG retrieval,
streaming chat, sticker workflow, prompt templates, AI diary, and AI moments.

## Core Features

- Multi-LLM gateway for OpenAI, DeepSeek, Gemini, Claude, and NovelAI
- Structured memory with 6 memory tables, CAS conflict handling, and audit log
- RAG pipeline powered by pgvector, importance scoring, and rolling compression
- SSE streaming chat with conversation branching and regeneration
- Sticker system with custom packs and `[sticker:keyword]` auto matching
- Prompt engine with drag-and-drop templates and `{{namespace.key}}` injection
- AI diary and social moments generated from conversation context
- Image generation in chat flow (NovelAI + Gemini)
- Token usage ledger, daily aggregation, and history charts

## Architecture

```text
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
| --- | --- |
| Frontend | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS 4, Zustand, shadcn/ui |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2.0 (async), Pydantic v2 |
| Database | PostgreSQL 16 + pgvector |
| Cache | Redis 7 |
| Auth | JWT (HS256) with access/refresh rotation |

## Quick Start

### Prerequisites

- Docker + Docker Compose v2
- For local development: Python 3.12+ and Node.js 20+

### Production Deployment (Docker Compose)

```bash
# 1) Clone repository
git clone <repo-url> blackbox && cd blackbox

# 2) Create env file
cp .env.example .env

# 3) Edit .env at minimum:
#    SECRET_KEY (random 64-char string)
#    POSTGRES_PASSWORD (strong password)
#    ENCRYPTION_KEY (follow .env.example instruction)

# 4) Start services
docker compose up -d --build

# 5) Verify
docker compose ps
curl http://localhost:8000/health
```

Default endpoints:

- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- Swagger UI: http://localhost:8000/docs

### Local Development

```bash
# 1) Start infra only (PostgreSQL + Redis)
docker compose -f docker-compose.dev.yml up -d

# 2) Backend
cd backend
python -m venv .venv
# Windows
.venv/Scripts/activate
# Linux/macOS
source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000

# 3) Frontend (new terminal)
cd frontend
npm install
npm run dev
```

Frontend runs on `http://localhost:3000` and proxies `/api/*` to backend.

### Environment File Strategy

Runtime env files:

- `.env` for production
- `.env.dev` for development/test

Template mapping:

- `.env.example` -> `.env`
- `.env.dev.example` -> `.env.dev`

```bash
cp .env.example .env
cp .env.dev.example .env.dev
```

Common E2E image-flow variables in `.env.dev`:

- `E2E_LLM_BASE_URL`
- `E2E_LLM_API_KEY`
- `E2E_NOVELAI_API_KEY`

### Windows Dev Orchestrator

Use the unified script:

```powershell
pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/dev-orchestrator.ps1 Doctor
pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/dev-orchestrator.ps1 Rebuild
pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/dev-orchestrator.ps1 Start
```

Actions:

- `Start`: start local dev environment
- `Stop`: stop local dev environment
- `Status`: inspect runtime status
- `Rebuild`: clean and rebuild everything
- `Doctor`: check dependencies, ports, docker health

## Environment Variables

| Variable | Default | Required | Description |
| --- | --- | --- | --- |
| `DATABASE_URL` | `postgresql+asyncpg://blackbox:blackbox@postgres:5432/blackbox` | Yes | PostgreSQL connection string |
| `REDIS_URL` | `redis://redis:6379/0` | Yes | Redis connection string |
| `SECRET_KEY` | `change-me-in-production` | Yes | JWT signing key |
| `POSTGRES_DB` | `blackbox` | No | Database name |
| `POSTGRES_USER` | `blackbox` | No | Database user |
| `POSTGRES_PASSWORD` | `blackbox` | Yes | Database password |
| `ENCRYPTION_KEY` | empty | Yes | Base64-encoded 32-byte encryption key |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | No | Backend URL baked into frontend build |
| `BACKEND_PORT` | `8000` | No | Backend host port |
| `FRONTEND_PORT` | `3000` | No | Frontend host port |
| `JWT_ACCESS_TTL_MINUTES` | `15` | No | Access token lifetime (minutes) |
| `JWT_REFRESH_TTL_DAYS` | `7` | No | Refresh token lifetime (days) |

Generate `ENCRYPTION_KEY`:

```bash
python -c "import base64,os; print(base64.b64encode(os.urandom(32)).decode())"
```

## API Overview

Base path: `/api/v1/`. Auth header:
`Authorization: Bearer <token>`.

| Domain | Prefix | Key Operations |
| --- | --- | --- |
| Auth | `/auth` | register, login, token refresh |
| Characters | `/characters` | CRUD, memory toggles |
| Conversations | `/conversations` | CRUD, SSE chat, branches, regenerate, edit |
| Memory | `/memory` | CRUD, AI CAS update, visibility config |
| Media | `/media` | upload, list, serve, delete |
| Stickers | `/stickers` | pack/sticker CRUD, search, keyword matching |
| Providers | `/providers/credentials` | provider credential CRUD and validation |
| Model Config | `/settings/models` | task-level model assignment |
| Prompts | `/prompts` | template/block CRUD, reorder, render preview |
| Diary | `/diary` | list, date query, generate |
| Moments | `/moments` | feed, generate, like, comment |
| Token Usage | `/usage/tokens` | history and summary |
| Backup | `/data` | import, export, backup list |

## Project Structure

```text
blackbox/
├── backend/                  # FastAPI backend
│   ├── app/
│   │   ├── main.py           # app entrypoint
│   │   ├── config.py         # settings
│   │   ├── models/           # SQLAlchemy ORM
│   │   ├── schemas/          # Pydantic schemas
│   │   ├── routers/          # API handlers
│   │   ├── services/         # business logic
│   │   │   ├── llm/          # multi-provider adapters
│   │   │   └── rag/          # retrieval pipeline
│   │   └── deps.py           # dependencies
│   ├── alembic/              # migrations
│   └── requirements.txt
├── frontend/                 # Next.js frontend
│   ├── src/
│   │   ├── app/              # App Router pages
│   │   ├── components/       # UI components
│   │   ├── hooks/            # custom hooks
│   │   ├── stores/           # Zustand stores
│   │   └── lib/              # utilities
│   └── package.json
├── tests/                    # integration/performance tests
├── docker-compose.yml        # production compose
├── docker-compose.dev.yml    # dev infra compose
├── .env.example              # production env template
├── .env.dev.example          # dev/test env template
└── storage/                  # runtime storage
```

## Testing

### End-to-End Smoke Test

```bash
cd backend
.venv/Scripts/activate
python ../tests/e2e_smoke_test.py --base-url http://localhost:8000

# Skip LLM-dependent scenarios
python ../tests/e2e_smoke_test.py --skip-llm
```

### Performance Benchmark

```bash
python ../tests/perf_benchmark.py --base-url http://localhost:8000 --iterations 10

# Skip SSE benchmarks
python ../tests/perf_benchmark.py --skip-llm
```

## Database Migration

```bash
cd backend
alembic upgrade head
alembic downgrade -1
alembic revision -m "desc"
```

## LLM Provider Setup

1. Open the Settings page in web UI.
2. Add provider API keys (OpenAI / DeepSeek / Gemini / Claude / NovelAI).
3. Assign models by task type (`main_chat`, `embedding`, `image_generation`, etc.).
4. Save and start chatting.

API keys are encrypted at rest via AES-256-GCM.

## License

This project is proprietary software.
