# BlackBox

AI companion with long-term memory -- a full-stack web application combining RAG-powered structured memory, multi-LLM gateway, streaming chat with branching, sticker system, prompt template engine, and social features (diary/moments).

## Architecture Overview

- **Backend**: Python 3.12 / FastAPI + SQLAlchemy 2.0 (async) + PostgreSQL (pgvector) + Redis
- **Frontend**: Next.js 16 (App Router) / React 19 / TypeScript / Tailwind CSS 4 / Zustand / shadcn/ui
- **Infrastructure**: Docker Compose (pgvector/pg16, redis:7-alpine, backend, frontend)
- **Auth**: JWT (HS256) with access/refresh token rotation, bcrypt password hashing, Redis token blacklist
- **LLM Integration**: Multi-provider adapter pattern (OpenAI, DeepSeek, Gemini, Claude, NovelAI) with per-task routing
- **Data Isolation**: All data scoped by `user_id`; memory further scoped by `character_id`

## Module Structure

```mermaid
graph TD
    A["BlackBox"] --> B["backend"]
    A --> C["frontend"]
    A --> D["openspec"]

    B --> B1["app/routers"]
    B --> B2["app/models"]
    B --> B3["app/services"]
    B --> B4["app/services/llm"]
    B --> B5["app/services/rag"]
    B --> B6["alembic"]

    C --> C1["src/app"]
    C --> C2["src/components"]
    C --> C3["src/hooks"]
    C --> C4["src/stores"]
    C --> C5["src/lib"]

    click B "./backend/CLAUDE.md" "Backend module docs"
    click C "./frontend/CLAUDE.md" "Frontend module docs"
```

## Module Index

| Module | Path | Language | Description |
|--------|------|----------|-------------|
| backend | `backend/` | Python | FastAPI REST API server with 9 router modules, LLM gateway, RAG pipeline, memory system |
| frontend | `frontend/` | TypeScript | Next.js 16 App Router SPA with auth, chat, settings, character management |
| openspec | `openspec/` | Markdown | Design specifications and task tracking for all capabilities |

## Run & Develop

### Prerequisites

- Docker & Docker Compose (for PostgreSQL + Redis)
- Python 3.12+ with venv (backend)
- Node.js 20+ with npm (frontend)

### Local Development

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
# backend:8000, frontend:3000, postgres:5432, redis:6379
```

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `postgresql+asyncpg://blackbox:blackbox@localhost:5432/blackbox` | PostgreSQL connection |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection |
| `SECRET_KEY` | `change-me-in-production` | JWT signing key |
| `CORS_ORIGINS` | `["http://localhost:3000"]` | Allowed CORS origins |
| `STORAGE_PATH` | `/app/storage` | Local file storage root |
| `ENCRYPTION_KEY` | (empty) | Base64-encoded 32-byte AES-256-GCM key for API key encryption |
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

## Coding Conventions

- **Backend**:
  - Async-first (all DB operations via `AsyncSession`)
  - Pydantic v2 schemas for request/response validation
  - SQLAlchemy 2.0 mapped columns with type annotations
  - UUID primary keys everywhere
  - Alembic for sequential numbered migrations (`0001_`, `0002_`, ...)
  - Services layer separates business logic from routers
  - Router files map 1:1 to API domains

- **Frontend**:
  - Next.js App Router (`src/app/` directories)
  - Client components (`"use client"`) for interactive pages
  - Zustand for global state (chat store)
  - Custom hooks (`use-*.ts`) for API data fetching
  - shadcn/ui + Radix UI primitives for components
  - `api()` wrapper with automatic token refresh
  - SSE streaming via fetch + ReadableStream (not EventSource)

## AI Usage Guidelines

- The project uses OpenSpec for design and task tracking (`openspec/` directory).
- When modifying backend code, ensure router/schema/service/model layers stay consistent.
- Memory tables have a version-based CAS (Compare-And-Swap) mechanism -- respect `version` fields.
- LLM adapters follow an abstract base class pattern (`LLMAdapter`); new providers must implement `generate`, `stream`, `embed`, and `normalize_usage`.
- Prompt template variables use `{{namespace.key}}` syntax.
- The sticker system uses `[sticker:keyword]` markers in LLM output for automatic matching.

## Changelog

| Date | Action | Details |
|------|--------|---------|
| 2026-02-09 | Created | Initial architecture scan and documentation generation |
