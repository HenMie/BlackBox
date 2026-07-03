# BlackBox

[中文](README.md)

BlackBox is an AI companion platform for long-running conversations,
combining a multi-provider LLM gateway, structured memory, RAG retrieval,
streaming chat, stickers, prompt templates, calendar events, chat import,
admin controls, AI diary, and AI moments.

## Core Features

- Multi-LLM gateway for OpenAI, DeepSeek, Gemini, Claude, and NovelAI
- Structured memory with 6 memory tables, CAS conflict handling, and audit log
- RAG pipeline powered by pgvector, importance scoring, and rolling compression
- SSE streaming chat with conversation branching and regeneration
- Chat import for SillyTavern JSONL and LobeHub JSON history files
- Sticker system with custom packs and `[sticker:keyword]` auto matching
- Prompt engine with template/block management, prompt schemes, and `{{namespace.key}}` injection
- Calendar and anniversaries with month-view events and preference config
- Admin features: user management, audit logs, and global model presets
- User profiles with multi-profile management and default profile switching
- AI diary and social moments generated from conversation context
- Image generation in chat flow (NovelAI + Gemini)
- Rust workers for backup/import/export, memory rebuild, restore, maintenance, and scheduled jobs; Python TaskIQ is retained only for explicit rollback lanes
- Token usage ledger, daily aggregation, and history charts

## Architecture

```text
┌──────────────┐     ┌──────────────┐
│   Frontend   │────▶│   Gateway    │────▶│  Rust API    │
│  Next.js 16  │ API │    Nginx     │ API │ api-shell    │
│  React 19    │ SSE │  route map   │ SSE │ Rust workers │
│  Tailwind 4  │     │              │     │              │
└──────────────┘     └──────┬───────┘     └──────┬───────┘
                            │                    │
                    ┌───────┴────────────────────┴───────┐
                    │                                    │
              ┌─────┴─────┐                       ┌─────┴─────┐
              │ PostgreSQL │                       │   Redis   │
              │  pgvector  │                       │  7-alpine │
              └────────────┘                       └───────────┘
```

| Layer | Stack |
| --- | --- |
| Frontend | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS 4, Zustand, shadcn/ui |
| Backend | Rust workspace (`api-shell`, workers, `provider-gateway`, `memory-rag`, `runtime-kernel`); Python/FastAPI remains for migrations, Alembic, and explicit rollback surfaces |
| Database | PostgreSQL 16 + pgvector |
| Cache | Redis 7 |
| Auth | JWT (HS256) with access/refresh rotation |

## Quick Start

### Prerequisites

- Docker + Docker Compose v2
- For local development: Rust toolchain, Python 3.12+ (Alembic/tests/rollback tooling), and Node.js 20+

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
docker compose up -d

# 5) Verify
docker compose ps
curl http://localhost:3000/healthz
curl http://localhost:3000/api/v1/auth/register-status
```

Default endpoints:

- Frontend / gateway: http://localhost:3000
- API entrypoint: http://localhost:3000/api
- Rust API: internal compose service `blackbox-rust-api:8080`; local `make dev` uses `http://localhost:8080`
- Swagger UI: the default Rust runtime does not expose FastAPI Swagger; start the Python rollback API separately for `http://localhost:8000/docs`

### Local Development

The default local stack now runs Rust. `make dev` starts PostgreSQL, Redis, Alembic migrations, the Rust API, Rust workers, and the frontend. It does not start Python `uvicorn` or TaskIQ.

```bash
# 1) First-time setup
make dev-setup

# 2) Start the full Rust dev stack
make dev
```

Default endpoints:

- Frontend: `http://localhost:3000`
- Rust API: `http://localhost:8080`
- Frontend `/api/*` proxy: defaults to the Rust API (`BACKEND_ORIGIN=http://127.0.0.1:8080`)

Useful split targets:

```bash
make dev-infra      # PostgreSQL + Redis
make dev-migrate    # Alembic migrations (Python remains schema migration truth)
make dev-rust-api
make dev-rust-memory-writeback-worker
make dev-rust-memory-rebuild-worker
make dev-rust-export-worker
make dev-rust-backup-worker
make dev-rust-restore-worker
make dev-rust-maintenance-worker
make dev-frontend
```

Python rollback targets remain available but are not part of the default runtime path:

```bash
make dev-backend    # Python FastAPI rollback API
make dev-worker     # Python TaskIQ rollback worker
make dev-scheduler  # Python TaskIQ rollback scheduler
```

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
- `E2E_LLM_MODEL`
- `E2E_EMBEDDING_MODEL`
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
| `SECRET_KEY` | `change-me-to-a-random-64-char-string` | Yes | JWT signing key |
| `POSTGRES_DB` | `blackbox` | No | Database name |
| `POSTGRES_USER` | `blackbox` | No | Database user |
| `POSTGRES_PASSWORD` | `blackbox` | Yes | Database password |
| `POSTGRES_PORT` | `5432` | No | Exposed PostgreSQL port |
| `REDIS_PORT` | `6379` | No | Exposed Redis port |
| `STORAGE_PATH` | `/app/storage` | No | Storage path for media and import/export artifacts |
| `CORS_ORIGINS` | `["http://localhost:3000"]` | No | Allowed CORS origins (JSON array) |
| `ENCRYPTION_KEY` | empty | Yes | Base64-encoded 32-byte encryption key |
| `NEXT_PUBLIC_API_URL` | `/api` | No | Frontend API base URL (default uses `/api` proxy) |
| `BACKEND_PORT` | `8000` | No | Python rollback API container port; not exposed by the default production entrypoint |
| `RUST_API_PORT` | `8080` | No | Rust API host port |
| `DEFAULT_API_UPSTREAM` | `blackbox-rust-api:8080` / `127.0.0.1:8080` | No | Default `/api` upstream; production/dev templates point to the Rust API |
| `RUST_RUNTIME_MODE` | `candidate_write` | No | Rust API/worker runtime mode |
| `BACKEND_ORIGIN` | `http://127.0.0.1:8080` | No | Frontend dev proxy upstream |
| `FRONTEND_PORT` | `3000` | No | Frontend host port |
| `ADMIN_EMAIL` | unset | No | User email auto-promoted to admin on startup |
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
| Admin | `/admin` | admin user management, audit logs, system stats |
| Admin Model Presets | `/admin/model-presets` | global model preset CRUD, validation, decrypt |
| User Profiles | `/user-profiles` | profile CRUD and set-default |
| Characters | `/characters` | CRUD, memory toggles |
| Conversations | `/conversations` | CRUD, SSE chat, branches, regenerate, edit, history import |
| Memory | `/memory` | CRUD, AI CAS, visibility, table schemes/fill, rebuild jobs |
| Media | `/media` | upload, list, serve, delete |
| Stickers | `/stickers` | pack/sticker CRUD, search, keyword matching |
| Providers | `/providers/credentials` | provider credential CRUD and validation |
| Model Config | `/settings/models` | task-level model assignment |
| Model Presets | `/model-presets` | read-only global presets and validation |
| Prompt Schemes | `/prompt-schemes` | prompt scheme CRUD and character bindings |
| Prompts | `/prompts` | template/block CRUD, reorder, render preview |
| Calendar | `/calendar` | month view, anniversaries CRUD, festival preferences |
| Diary | `/social` | available as an in-page social tab for list, date query, and generate |
| Moments | `/social` | available as an in-page social tab for feed, generate, like, and comment |
| Token Usage | `/usage/tokens` | history and summary |
| Backup / Export / Restore / Import | `/data` | public ingress is routed through Rust/gateway; Python remains only as explicit rollback/compat tooling |

## Project Structure

```text
blackbox/
├── rust/                     # default backend runtime (API shell, workers, provider gateway, memory-rag)
│   ├── Cargo.toml
│   └── crates/
├── backend/                  # Python migration/test/rollback tooling surface
│   ├── app/                  # FastAPI compatibility / rollback surfaces
│   ├── tests/                # pytest contract, audit, and migration guard suites
│   ├── alembic/              # migrations
│   └── requirements.txt
├── frontend/                 # Next.js frontend
│   ├── src/
│   │   ├── app/              # App Router pages
│   │   ├── components/       # UI components
│   │   ├── hooks/            # custom hooks
│   │   ├── stores/           # Zustand stores
│   │   └── lib/              # API/SSE utilities
│   ├── tests/                # frontend Vitest suite
│   └── package.json
├── e2e/                      # Playwright E2E suite
├── tests/                    # cross-stack smoke/perf scripts
├── scripts/                  # dev, migration, audit, and Rust cutover materializer scripts
├── docker-compose.yml        # production compose
├── docker-compose.dev.yml    # dev infra compose
├── Makefile                  # cross-platform dev/test commands
├── .env.example              # production env template
├── .env.dev.example          # dev/test env template
└── storage/                  # runtime storage
```

## Testing

### Unit and Integration Tests

```bash
# Backend tests
cd backend
.venv/Scripts/activate
python -m pytest

# Frontend tests
cd frontend
npm test

# E2E (Playwright)
cd e2e
npx playwright test
```

### End-to-End Smoke Test

```bash
cd backend
.venv/Scripts/activate
python ../tests/e2e_smoke_test.py --base-url http://localhost:8080

# Skip LLM-dependent scenarios
python ../tests/e2e_smoke_test.py --skip-llm
```

### Performance Benchmark

```bash
python ../tests/perf_benchmark.py --base-url http://localhost:8080 --iterations 10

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
