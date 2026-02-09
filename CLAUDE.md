# BlackBox

AI companion with long-term memory -- a full-stack web application combining RAG-powered structured memory, multi-LLM gateway, streaming chat with branching, sticker system, prompt template engine, image generation, social features (diary/moments), data backup/restore, and i18n support.

## Architecture Overview

- **Backend**: Python 3.12 / FastAPI + SQLAlchemy 2.0 (async) + PostgreSQL (pgvector) + Redis + TaskIQ
- **Frontend**: Next.js 16 (App Router) / React 19 / TypeScript / Tailwind CSS 4 / Zustand / shadcn/ui / next-intl
- **Infrastructure**: Docker Compose (pgvector/pg16, redis:7-alpine, backend, frontend)
- **Auth**: JWT (HS256) with access/refresh token rotation, bcrypt password hashing, Redis token blacklist
- **LLM Integration**: Multi-provider adapter pattern (OpenAI, DeepSeek, Gemini, Claude, NovelAI) with per-task routing
- **Task Queue**: TaskIQ with Redis backend for async jobs (memory writeback, image generation, backup/restore)
- **Data Isolation**: All data scoped by `user_id`; memory further scoped by `character_id`
- **i18n**: next-intl with zh-CN (default) and en locales, cookie-based locale detection

## Module Structure

```mermaid
graph TD
    A["BlackBox"] --> B["backend"]
    A --> C["frontend"]
    A --> D["openspec"]
    A --> E["scripts"]

    B --> B1["app/routers (13)"]
    B --> B2["app/models (12)"]
    B --> B3["app/services"]
    B --> B4["app/services/llm"]
    B --> B5["app/services/rag"]
    B --> B6["alembic (12 migrations)"]

    C --> C1["src/app (7 routes)"]
    C --> C2["src/components (42 files)"]
    C --> C3["src/hooks (10 files)"]
    C --> C4["src/stores"]
    C --> C5["src/lib"]
    C --> C6["src/i18n"]

    click B "./backend/CLAUDE.md" "Backend module docs"
    click C "./frontend/CLAUDE.md" "Frontend module docs"
```

## Module Index

| Module | Path | Language | Description |
|--------|------|----------|-------------|
| backend | `backend/` | Python | FastAPI REST API server with 13 router modules, LLM gateway, RAG pipeline, memory system, image gen, social, backup |
| frontend | `frontend/` | TypeScript | Next.js 16 App Router SPA with auth, chat, social (diary+moments), settings, i18n (zh-CN/en) |
| openspec | `openspec/` | Markdown | Design specifications and task tracking (18 capability specs + dev-local-config) |
| scripts | `scripts/` | PowerShell | Windows one-click dev environment orchestrator (Start/Stop/Status) |

## Run & Develop

### Prerequisites

- Docker & Docker Compose (for PostgreSQL + Redis)
- Python 3.12+ with venv (backend)
- Node.js 20+ with npm (frontend)

### One-Click (Windows)

```powershell
# Start everything (Docker infra + migrations + backend + frontend)
pwsh scripts/dev-orchestrator.ps1 Start

# Stop everything
pwsh scripts/dev-orchestrator.ps1 Stop

# Check status
pwsh scripts/dev-orchestrator.ps1 Status
```

### Manual Local Development

```bash
# 1. Start infrastructure services only
docker compose -f docker-compose.dev.yml up -d

# 2. Backend
cd backend
python -m venv .venv
.venv/Scripts/activate        # Windows
# source .venv/bin/activate   # Linux/macOS
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000

# 3. Frontend
cd frontend
npm install
npm run dev
# App runs at http://localhost:3000, proxies /api/* to backend:8000
```

### Production (Docker Compose)

```bash
docker compose up --build -d
# backend:8000, frontend:3000, postgres:5432 (internal), redis:6379 (internal)
```

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `postgresql+asyncpg://blackbox:blackbox@localhost:5432/blackbox` | PostgreSQL connection |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection (also used by TaskIQ broker) |
| `SECRET_KEY` | `change-me-in-production` | JWT signing key |
| `CORS_ORIGINS` | `["http://localhost:3000"]` | Allowed CORS origins |
| `STORAGE_PATH` | `/app/storage` | Local file storage root |
| `ENCRYPTION_KEY` | (empty) | Base64-encoded 32-byte AES-256-GCM key for API key encryption |
| `MAX_UPLOAD_SIZE_MB` | `50` | Maximum file upload size |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | Backend URL for frontend |

## Test Strategy

- **Status**: No test framework or test files currently exist in the repository.
- **Recommendation**: Add pytest (backend) and Vitest/Playwright (frontend).

## API Overview

All API routes prefixed with `/api/v1/`. Authentication via `Authorization: Bearer <token>` header.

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
| Diary | `/diary` | get by date, list by range, dates calendar, generate |
| Moments | `/moments` | feed (cursor-based), like (toggle), comment, interactions, generate |
| Token Usage | `/usage/tokens` | history, daily summary, manual aggregation |
| Backup | `/data` | list backups, restore, export, download, import, job status |

## Coding Conventions

- **Backend**:
  - Async-first (all DB operations via `AsyncSession`)
  - Pydantic v2 schemas for request/response validation
  - SQLAlchemy 2.0 mapped columns with type annotations
  - UUID primary keys everywhere
  - Alembic for sequential numbered migrations (`0001_`, `0002_`, ...)
  - Services layer separates business logic from routers
  - Router files map 1:1 to API domains (13 routers currently)
  - TaskIQ for async background tasks (memory writeback, image gen, backup)

- **Frontend**:
  - Next.js App Router (`src/app/` directories)
  - Client components (`"use client"`) for interactive pages
  - Zustand for global state (chat store)
  - Custom hooks (`use-*.ts`) for API data fetching (10 hooks)
  - shadcn/ui + Radix UI primitives for components
  - `api()` wrapper with automatic token refresh
  - SSE streaming via fetch + ReadableStream (not EventSource)
  - i18n via next-intl with cookie-based locale (`zh-CN` default, `en`)
  - Framer Motion for page transitions
  - Tiptap rich text editor for chat input

## AI Usage Guidelines

- The project uses OpenSpec for design and task tracking (`openspec/` directory).
- When modifying backend code, ensure router/schema/service/model layers stay consistent.
- Memory tables have a version-based CAS (Compare-And-Swap) mechanism -- respect `version` fields.
- LLM adapters follow an abstract base class pattern (`LLMAdapter`); new providers must implement `generate`, `stream`, `embed`, and `normalize_usage`.
- Prompt template variables use `{{namespace.key}}` syntax.
- The sticker system uses `[sticker:keyword]` markers in LLM output for automatic matching.
- Image generation uses `image###(...)###` tag markers in LLM output for inline image generation.
- The social page (`/social`) is the unified entry point for diary and moments -- `/diary` and `/moments` redirect there.

## Changelog

| Date | Action | Details |
|------|--------|---------|
| 2026-02-10 | Updated | Added 4 new routers (diary, moments, backup, token_usage) to API overview; documented TaskIQ async jobs, image generation pipeline, i18n support, dev orchestrator script, social page routing, new frontend components and hooks |
| 2026-02-09 | Created | Initial architecture scan and documentation generation |
