[Root](../CLAUDE.md) > **backend**

# Backend Module

FastAPI REST API server powering BlackBox. Provides JWT authentication, multi-table memory system, multi-LLM gateway, SSE streaming chat, RAG pipeline, media storage, sticker system, and prompt template engine.

## Module Role

Serves as the sole API layer for the frontend. All endpoints are RESTful (JSON) except chat responses which use SSE (Server-Sent Events). Data is isolated per user, with memory further scoped per AI character.

## Entry & Startup

- **Entry point**: `app/main.py` -- creates `FastAPI` app, registers CORS middleware and 9 routers
- **Config**: `app/config.py` -- `pydantic-settings` based, reads from `.env`
- **Database**: `app/db.py` -- SQLAlchemy async engine + session factory
- **Redis**: `app/redis.py` -- Redis client for token blacklisting
- **Startup command**: `uvicorn app.main:app --host 0.0.0.0 --port 8000`
- **Dockerfile**: Multi-stage Python 3.12-slim, installs system deps (libpq-dev), copies app

## API / Routers

| Router File | Prefix | Tag | Endpoints |
|-------------|--------|-----|-----------|
| `routers/auth.py` | `/api/v1/auth` | auth | POST register, login, refresh |
| `routers/characters.py` | `/api/v1/characters` | characters | CRUD + PATCH memory-toggles |
| `routers/conversations.py` | `/api/v1/conversations` | conversations | CRUD, GET messages, POST messages (SSE), branches, regenerate, edit, delete |
| `routers/memory.py` | `/api/v1/memory` | memory | GET/POST/PATCH/DELETE by table + AI CAS update + visibility config |
| `routers/media.py` | `/api/v1/media` | media | POST upload, GET list, GET serve, DELETE |
| `routers/stickers.py` | `/api/v1/stickers` | stickers | packs CRUD, stickers CRUD, search, match |
| `routers/providers.py` | `/api/v1/providers/credentials` | providers | CRUD + validate |
| `routers/model_config.py` | `/api/v1/settings/models` | model-config | GET list, GET by task, PATCH upsert |
| `routers/prompts.py` | `/api/v1/prompts` | prompts | templates CRUD, blocks CRUD, reorder, render-preview |

## Key Dependencies & Configuration

**Core** (`requirements.txt`):
- `fastapi 0.115.*`, `uvicorn 0.34.*`, `pydantic-settings 2.7.*`
- `sqlalchemy[asyncio] 2.0.*`, `asyncpg 0.30.*`, `alembic 1.14.*`, `pgvector 0.3.*`
- `python-jose[cryptography] 3.3.*`, `passlib[bcrypt] 1.7.*`
- `redis[hiredis] 5.2.*`
- `httpx 0.28.*` (for provider validation)
- `python-magic 0.4.*`, `Pillow 11.*`, `aiofiles 24.*`

**Settings** (`app/config.py`):
- `DATABASE_URL`, `REDIS_URL`, `SECRET_KEY`
- `JWT_ACCESS_TTL_MINUTES` (15), `JWT_REFRESH_TTL_DAYS` (7)
- `CORS_ORIGINS`, `STORAGE_PATH`, `MAX_UPLOAD_SIZE_MB` (50)
- `ENCRYPTION_KEY` (AES-256-GCM for API keys)

## Data Model

### Core Tables

| Model | Table | Description |
|-------|-------|-------------|
| `User` | `users` | id (UUID), email, password_hash, display_name, timezone, status |
| `AICharacter` | `ai_characters` | Per-user AI persona with embedding_model, embedding_dim, memory toggles |
| `Conversation` | `conversations` | user_id + character_id scoped, title, status (active/archived) |
| `Message` | `messages` | Tree structure (parent_id), role, content, is_active, is_deleted, JSONB metadata, regen_group_id |
| `MessageMedia` | `message_media` | Links messages to media assets with display_order |

### Memory Tables (6 structured tables)

| Model | Table | Type | Description |
|-------|-------|------|-------------|
| `MemoryWorldAnchor` | `memory_world_anchor` | Single-row | World/environment state per character |
| `MemoryMentalState` | `memory_mental_state` | Single-row | Character's mental/emotional state |
| `MemoryCharacter` | `memory_characters` | Multi-row | Important people with name, relationship, description |
| `MemoryTask` | `memory_tasks` | Multi-row | Tasks/plans with title, status |
| `MemoryChatSummary` | `memory_chat_summaries` | Multi-row | Conversation summaries with source_date |
| `MemoryEvent` | `memory_events` | Multi-row | Scheduled/past events with event_date |

All memory tables have: `user_id`, `character_id`, `content` (JSONB), `version` (for CAS), timestamps.

### Supporting Tables

| Model | Table | Description |
|-------|-------|-------------|
| `MemoryVisibilityConfig` | `memory_visibility_config` | Per-character table visibility/order |
| `MemoryAuditLog` | `memory_audit_logs` | Change tracking (source: user_manual/ai_auto/ai_auto_discarded) |
| `MediaAsset` | `media_assets` | Uploaded files: path, mime, size, checksum, dimensions |
| `StickerPack` / `Sticker` | `sticker_packs` / `stickers` | User sticker collections with emotion_tags, trigger_keywords |
| `PromptTemplate` / `PromptBlock` | `prompt_templates` / `prompt_blocks` | Template engine: scope, is_active, ordered blocks with priority |
| `TokenUsageLedger` / `TokenUsageDaily` / `AsyncJob` | `token_usage_*` / `async_jobs` | Token tracking and async job management |
| `UserProviderCredential` | `user_provider_credentials` | Encrypted LLM API keys per provider |
| `UserModelProfile` | `user_model_profiles` | Per-task-type model assignment (main_chat, embedding, etc.) |
| `ExternalDataSource` | `external_data_sources` | External data integration points |
| `ChatMemoryVector` | `chat_memory_vectors` | pgvector embeddings for RAG retrieval |

## Services Architecture

| Service | File | Responsibility |
|---------|------|----------------|
| `services/chat.py` | Chat | SSE streaming, message persistence, LLM invocation, sticker resolution |
| `services/memory.py` | Memory | CRUD with CAS, audit logging, single-row upsert |
| `services/prompt.py` | Prompt | Variable resolution `{{ns.key}}`, block assembly, token budget trimming |
| `services/media.py` | Media | File I/O, MIME validation, checksum, image dimensions |
| `services/sticker.py` | Sticker | Keyword matching, `[sticker:keyword]` marker parsing, context injection |
| `services/crypto.py` | Crypto | AES-256-GCM encrypt/decrypt for provider API keys |
| `services/embedding.py` | Embedding | Dimension validation and locking per character |
| `services/llm/gateway.py` | LLM Gateway | `ModelPolicy.resolve()` -- maps (user, task_type) to configured adapter |
| `services/llm/base.py` | LLM Base | Abstract `LLMAdapter` with generate/stream/embed/vision/generate_image |
| `services/llm/openai_adapter.py` | OpenAI | OpenAI + DeepSeek (via base_url override) |
| `services/llm/gemini_adapter.py` | Gemini | Google Gemini API |
| `services/llm/claude_adapter.py` | Claude | Anthropic Claude API |
| `services/llm/novelai_adapter.py` | NovelAI | NovelAI image generation |
| `services/rag/chunker.py` | RAG Chunker | Splits conversation turns into TextChunks with metadata |
| `services/rag/embedding.py` | RAG Embedding | embed_text/embed_texts via user's configured provider |
| `services/rag/retriever.py` | RAG Retriever | Cosine similarity search on chat_memory_vectors |

## Database Migrations

Alembic migrations in `alembic/versions/`, sequentially numbered:

| Migration | Description |
|-----------|-------------|
| `0001_pgvector` | Enable pgvector extension |
| `0002_users` | Users table |
| `0003_ai_characters` | AI characters table |
| `0004_memory_tables` | 6 memory tables |
| `0005_memory_config` | Visibility config + audit log |
| `0006_media` | Media assets |
| `0007_conversations` | Conversations + messages + message_media |
| `0008_social` | AI diary + moments |
| `0009_prompts` | Prompt templates + blocks |
| `0010_token_usage` | Token ledger + daily + async jobs |
| `0011_providers` | Provider credentials + model profiles + data sources |
| `0012_vectors` | Chat memory vectors (pgvector) |

Run: `alembic upgrade head`

## Test & Quality

- **Tests**: None currently exist. No test directory or test files found.
- **Linting**: No explicit linter config (no ruff, flake8, or mypy config).
- **Type hints**: Used extensively via SQLAlchemy 2.0 `Mapped[]` annotations.

## FAQ

- **Q: How does memory conflict resolution work?**
  A: AI writes use CAS (Compare-And-Swap) via `version` field. If `expected_version` does not match the current version, the AI write is discarded. User edits always succeed and increment version. All changes are audit-logged.

- **Q: How does the LLM gateway route requests?**
  A: `ModelPolicy.resolve(db, user_id, task_type)` looks up the user's `UserModelProfile` for the given task type, retrieves and decrypts their provider credential, then instantiates the appropriate adapter class.

- **Q: How does SSE streaming work?**
  A: The `stream_chat_response` generator yields SSE events: `message_start` -> N x `content_chunk` -> `token_usage` -> `done` (or `error`). The router wraps it in a `StreamingResponse` with `text/event-stream` content type.

## Related Files

```
backend/
  app/
    main.py              # FastAPI app entry
    config.py            # Settings (pydantic-settings)
    db.py                # SQLAlchemy engine + session
    redis.py             # Redis client
    auth.py              # JWT + bcrypt utilities
    deps.py              # get_current_user dependency
    models/              # SQLAlchemy ORM models (12 files)
    schemas/             # Pydantic request/response schemas
    routers/             # API route handlers (9 domain routers)
    services/            # Business logic
      llm/               # Multi-provider LLM adapters
      rag/               # RAG pipeline (chunker, embedding, retriever)
  alembic/
    versions/            # 12 numbered migrations
  requirements.txt
  Dockerfile
  .dockerignore
```

## Changelog

| Date | Action | Details |
|------|--------|---------|
| 2026-02-09 | Created | Initial scan and documentation |
