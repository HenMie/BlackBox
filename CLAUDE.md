# BlackBox

AI companion with long-term memory -- a full-stack web application combining RAG-powered structured memory, multi-LLM gateway, streaming chat with branching, sticker system, prompt template engine, image generation, social features (diary/moments), anniversary calendar, data backup/restore, and i18n support.

## Architecture Overview

- **Backend**: Python 3.12 / FastAPI 0.115 + SQLAlchemy 2.0 (async) + PostgreSQL (pgvector/pg16) + Redis 7 + TaskIQ
- **Frontend**: Next.js 16.1 (App Router) / React 19.2 / TypeScript 5 / Tailwind CSS 4 / Zustand 5 / shadcn/ui / next-intl 4
- **E2E Testing**: Playwright 1.50 (separate `e2e/` package, 15 spec files, 133+ test cases)
- **Infrastructure**: Docker Compose (pgvector/pg16, redis:7-alpine, backend, frontend) + Makefile + PowerShell orchestrator
- **Auth**: JWT (HS256) with access/refresh token rotation, bcrypt password hashing, Redis token blacklist
- **LLM Integration**: Multi-provider adapter pattern (OpenAI, DeepSeek, Gemini, Claude, NovelAI) with per-task routing and ModelPreset system
- **Task Queue**: TaskIQ with Redis backend for async jobs (memory writeback, image generation, backup/restore)
- **Data Isolation**: All data scoped by `user_id`; memory further scoped by `character_id`
- **Error Handling**: Centralized `AppError` exception hierarchy with global exception handler in `main.py`
- **i18n**: next-intl with zh-CN (default) and en locales, cookie-based locale detection

## Module Structure

```mermaid
graph TD
    A["BlackBox"] --> B["backend"]
    A --> C["frontend"]
    A --> D["e2e"]
    A --> E["scripts"]

    B --> B1["app/routers (19)"]
    B --> B2["app/models (18)"]
    B --> B3["app/schemas (20)"]
    B --> B4["app/services (34)"]
    B --> B5["app/services/llm (6)"]
    B --> B6["app/services/rag (7)"]
    B --> B7["alembic (1 consolidated migration)"]
    B --> B8["tests (41 test files)"]

    C --> C1["src/app (14 pages)"]
    C --> C2["src/components (63+22 files)"]
    C --> C3["src/hooks (25 files)"]
    C --> C4["src/stores"]
    C --> C5["src/lib (5 files)"]
    C --> C6["src/i18n"]
    C --> C7["tests (33 test files)"]

    D --> D1["tests (15 spec files)"]
    D --> D2["pages (6 page objects)"]
    D --> D3["fixtures"]

    click B "./backend/CLAUDE.md" "Backend module docs"
    click C "./frontend/CLAUDE.md" "Frontend module docs"
    click D "./e2e/CLAUDE.md" "E2E module docs"
    click E "./scripts/CLAUDE.md" "Scripts module docs"
```

## Module Index

| Module | Path | Language | Description |
|--------|------|----------|-------------|
| backend | `backend/` | Python | FastAPI REST API server with 19 router modules, admin panel, user profiles, LLM gateway with ModelPreset, RAG pipeline, memory system, table schemes, prompt variables, image gen, social, calendar, backup |
| frontend | `frontend/` | TypeScript | Next.js 16 App Router SPA with auth, chat, admin panel, user profiles, social (diary+moments), settings, calendar, i18n (zh-CN/en) |
| e2e | `e2e/` | TypeScript | Playwright E2E test suite with 15 spec files, 6 Page Objects, auth fixture, 133+ test cases across 15 modules |
| scripts | `scripts/` | PowerShell | Windows one-click dev environment orchestrator (Start/Stop/Status) |

## Run & Develop

### Prerequisites

- Docker & Docker Compose (for PostgreSQL + Redis)
- Python 3.12+ with venv (backend)
- Node.js 20+ with npm (frontend)
- GNU Make (optional, for `make` commands)

### One-Click (Windows)

```powershell
# Start everything (Docker infra + migrations + backend + frontend)
pwsh scripts/dev-orchestrator.ps1 Start

# Stop everything
pwsh scripts/dev-orchestrator.ps1 Stop

# Check status
pwsh scripts/dev-orchestrator.ps1 Status
```

### Makefile (Cross-Platform)

```bash
make dev-setup     # First-time setup (venv, deps, env files)
make dev           # Start full dev stack (infra + backend + frontend)
make dev-infra     # Start Docker infra only
make dev-migrate   # Run Alembic migrations
make test          # Run all unit tests (backend + frontend)
make test-backend  # Run backend pytest suite
make test-frontend # Run frontend vitest suite
make test-e2e      # Run Playwright E2E tests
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

### Backend (pytest)

- Framework: pytest with `asyncio_mode = "auto"`, coverage via `--cov=app`
- Test structure: `backend/tests/` with subdirectories `api/`, `unit/services/`, `unit/rag/`, `llm/`
- 41 test files covering: 19 API router tests, 14 service unit tests, 4 RAG unit tests, 2 LLM tests, 1 settings test, 1 auth utils test
- Run: `cd backend && python -m pytest` or `make test-backend`

### Frontend (Vitest)

- Framework: Vitest 4 + Testing Library + jsdom + MSW for API mocking
- Test structure: `frontend/tests/` with subdirectories `unit/lib/`, `unit/hooks/`, `unit/stores/`, `components/`
- 33 test files covering: 4 lib tests, 14 hooks tests, 1 store test, 14 component tests
- Run: `cd frontend && npm test` or `make test-frontend`

### E2E (Playwright)

- Framework: Playwright 1.50, Chromium project, Page Object pattern
- Test structure: `e2e/tests/` with 15 spec files + `e2e/pages/` with 6 page objects + `e2e/fixtures/` with auth bootstrap
- 133+ test cases across: auth, chat, characters, memory, prompts, stickers, media, social, calendar, settings, model-presets, backup, tokens, navigation, full-flow
- Run: `cd e2e && npx playwright test` or `make test-e2e`

## API Overview

All API routes prefixed with `/api/v1/`. Authentication via `Authorization: Bearer <token>` header.

| Domain | Prefix | Key Operations |
|--------|--------|----------------|
| Auth | `/auth` | register, login, refresh |
| Admin | `/admin` | dashboard stats, user CRUD (create/update/disable/delete), audit logs with pagination |
| Admin Model Presets | `/admin/model-presets` | global model preset CRUD (admin-only), validate, decrypt |
| Calendar | `/calendar` | month view, anniversaries CRUD, festival preferences |
| Characters | `/characters` | CRUD, memory toggles, template/scheme bindings |
| Conversations | `/conversations` | CRUD, messages (SSE streaming, cursor pagination), branches, regenerate, edit, batch delete |
| Memory | `/memory` | CRUD by table type, AI CAS update, visibility config, table-fill |
| Media | `/media` | upload, list, serve, delete |
| Stickers | `/stickers` | packs CRUD, stickers CRUD, search, keyword match |
| Providers | `/providers/credentials` | CRUD, validate API keys |
| Model Config | `/settings/models` | per-task-type model assignment |
| Model Presets | `/model-presets` | read-only access to global model presets, validate (no writeback) |
| Prompts | `/prompts` | templates CRUD, blocks CRUD, reorder, render preview |
| Prompt Schemes | `/prompt-schemes` | prompt scheme CRUD (chat/diary/moment scopes) |
| Diary | `/diary` | get by date, list by range, dates calendar, generate |
| Moments | `/moments` | feed (cursor-based), like (toggle), comment, interactions, generate |
| Token Usage | `/usage/tokens` | history, daily summary, manual aggregation, task_type filter |
| Backup | `/data` | list backups, restore, export, download, import, job status |
| User Profiles | `/user-profiles` | CRUD for user personas with default profile selection, prompt variable context |

## Coding Conventions

### Backend

- Async-first (all DB operations via `AsyncSession`)
- Pydantic v2 schemas for request/response validation
  - Base schemas in `app/schemas/base.py` (`OrmBase`, `TimestampedResponse`, `CreatedOnlyResponse`)
- SQLAlchemy 2.0 mapped columns with type annotations
  - DB mixins in `app/db.py` (`IDMixin`, `TimestampMixin`, `CreatedAtMixin`, `UserScopedMixin`)
- UUID primary keys everywhere
- Centralized string constants via `StrEnum` in `app/constants.py` (UserStatus, MemoryTable, TaskType, LLMProvider, etc.)
- Centralized business exceptions in `app/exceptions.py` (`AppError`, `NotFoundError`, `ConflictError`, `ValidationError`, `ForbiddenError`)
- Generic resource retrieval via `app/shortcuts.py` (`get_or_404`, `get_or_404_by`)
- Alembic for migrations (consolidated into single `0001_initial.py`)
- Services layer separates business logic from routers
- Router files map 1:1 to API domains (19 routers currently)
- TaskIQ for async background tasks (memory writeback, image gen, backup)
- Default prompt templates managed via JSON config with auto-create/self-heal pattern (`services/prompt_defaults.py`)
- Table fill temperature unified via `DEFAULT_SCHEME_TEMPERATURE` constant in `services/table_fill.py`
- Table schemes define customizable memory table structures per user (`services/table_scheme.py`), with JSON-based default scheme auto-provisioning
- Prompt variable system (`services/prompt_variables.py`) provides centralized variable definitions and async context builder for template rendering
- Admin service (`services/admin.py`) with role-based access (`get_admin_user` dependency), audit logging, and user management
- User profiles (`services/user_profile.py`) support multiple personas per user with default selection

### Frontend

- Next.js App Router (`src/app/` directories)
- Client components (`"use client"`) for interactive pages
- Zustand for global state (chat store)
- Custom hooks (`use-*.ts`) for API data fetching (25 hooks)
- shadcn/ui + Radix UI primitives for components
- `api()` wrapper with automatic token refresh (`src/lib/api.ts`)
- Login/register error resolution via typed error keys (`src/lib/login-error.ts`)
- SSE streaming via fetch + ReadableStream (not EventSource) (`src/lib/sse.ts`)
- i18n via next-intl with cookie-based locale (`zh-CN` default, `en`)
- Framer Motion for page transitions
- Tiptap rich text editor for chat input
- Streamdown for Markdown rendering with CJK optimization and SillyTavern-style quote highlighting

## AI Usage Guidelines

- When modifying backend code, ensure router/schema/service/model layers stay consistent.
- Use the centralized constants from `app/constants.py` (StrEnum) instead of raw strings.
- Use the exception classes from `app/exceptions.py` for business errors; they are auto-handled by the global exception handler.
- Use `get_or_404()` / `get_or_404_by()` from `app/shortcuts.py` for resource lookups.
- Use base schemas from `app/schemas/base.py` (`TimestampedResponse`, `CreatedOnlyResponse`) for response models.
- Memory tables have a version-based CAS (Compare-And-Swap) mechanism -- respect `version` fields.
- LLM adapters follow an abstract base class pattern (`LLMAdapter`); new providers must implement `generate`, `stream`, `embed`, and `normalize_usage`.
- The `ModelPolicy` class in `services/llm/gateway.py` resolves (user, task_type) to an adapter instance, with ModelPreset support.
- The `validate_api_key()` function in `services/provider_validation.py` probes provider endpoints with custom base_url fallback.
- The `validate_template_bindings()` and `validate_scheme_bindings()` in `services/character.py` enforce scope-matching for prompt templates/schemes.
- Default prompt templates are auto-created/self-healed via `services/prompt_defaults.py` using JSON config as Single Source of Truth.
- Prompt template variables use `{{namespace.key}}` syntax.
- The sticker system uses `[sticker:keyword]` markers in LLM output for automatic matching.
- Image generation uses `image###(...)###` tag markers in LLM output for inline image generation.
- The social page (`/social`) is the unified entry point for diary and moments -- `/diary` and `/moments` redirect there.
- The `SchemeModelWarning` component (`chat/scheme-model-warning.tsx`) proactively warns when prompt schemes lack model presets.
- The admin panel (`/admin`) requires `UserRole.ADMIN`; use `get_admin_user` dependency for admin-only routes. All admin actions are audit-logged via `AdminAuditLog`.
- Table schemes (`TableScheme` model) define customizable memory table structures; default scheme auto-provisioned per user via `services/table_scheme.py`.
- Prompt variables are centrally defined in `services/prompt_variables.py` with `VariableDefinition` dataclass; the context builder loads user profile, character, and temporal data for template rendering.
- User profiles (`UserProfile` model) allow multiple personas per user; the default profile provides context for prompt variable resolution.
- The `PromptInspector` component (`chat/prompt-inspector.tsx`) enables viewing full LLM prompt breakdown in the chat UI.
- Auto table-fill configuration (`AutoFillConfig` model) stores per-character settings for automatic memory table population.

## Changelog

| Date | Action | Details |
|------|--------|---------|
| 2026-02-15 | Updated | Major update: +2 routers (admin, user_profiles → 18 total), +4 models (admin_audit_log, auto_fill_config, table_scheme, user_profile → 18 total), +3 schemas (admin, table_scheme, user_profile → 20 total), +4 services (admin, prompt_variables, table_scheme, user_profile → 33 total), +3 tests (→ 40 total); frontend +3 pages (admin dashboard/logs/users, settings/profiles → 13 total), +7 hooks (→ 24 total), +4 business components (prompt-inspector, memory-vector-viewer, table-scheme-editor, variable-picker → 63 total), +2 tests (→ 33 total); new features: admin panel with audit logging, user profiles, table scheme management, prompt variable system, auto table-fill config |
| 2026-02-14 | Updated | Incremental update: created e2e/CLAUDE.md (15 specs, 6 page objects, auth fixture); backend +1 service (prompt_defaults.py), conversation schema gains MessagePage/BatchDelete/BranchSwitch, tests corrected to 37 (API 17, services 12, RAG 4, LLM 2, other 2); frontend +2 chat components (markdown-renderer, scheme-model-warning), +1 UI (alert-dialog), hooks corrected to 17, components to 59+22, tests corrected to 31; e2e page objects corrected to 6 (+social.page.ts); documented streamdown dependency and DEFAULT_SCHEME_TEMPERATURE constant |
| 2026-02-12 | Updated | Full rescan: added e2e module (Playwright 15 specs, 133+ cases); updated to 16 routers (added calendar); updated to 14 models (added calendar, table_fill_scheme); documented new backend framework files (constants.py, exceptions.py, shortcuts.py, schemas/base.py, services/character.py, services/provider_validation.py); updated test strategy with actual counts; noted alembic migration consolidation to single 0001_initial.py; added Makefile commands; added frontend login-error.ts; updated hook count |
| 2026-02-10 | Updated | Added 4 new routers (diary, moments, backup, token_usage) to API overview; documented TaskIQ async jobs, image generation pipeline, i18n support, dev orchestrator script, social page routing, new frontend components and hooks |
| 2026-02-09 | Created | Initial architecture scan and documentation generation |
