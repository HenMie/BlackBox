[Root](../CLAUDE.md) > **backend**

# Backend Module

FastAPI REST API server powering BlackBox. Provides JWT authentication, multi-table memory system, multi-LLM gateway, SSE streaming chat, RAG pipeline with async writeback, image generation, media storage, sticker system, prompt template engine, social features (diary/moments), data backup/restore, and token usage tracking.

## Module Role

Serves as the sole API layer for the frontend. All endpoints are RESTful (JSON) except chat responses which use SSE (Server-Sent Events). Data is isolated per user, with memory further scoped per AI character. Background tasks (memory writeback, image generation, backup/restore) run via TaskIQ with Redis as the message broker.

## Entry & Startup

- **Entry point**: `app/main.py` -- creates `FastAPI` app, registers CORS middleware and 13 routers, exposes `/health` endpoint
- **Config**: `app/config.py` -- `pydantic-settings` based, reads from `.env`
- **Database**: `app/db.py` -- SQLAlchemy async engine + session factory
- **Redis**: `app/redis.py` -- Redis client for token blacklisting
- **Task broker**: `app/taskiq_broker.py` -- TaskIQ `ListQueueBroker` using Redis URL
- **Auth deps**: `app/deps.py` -- `get_current_user` FastAPI dependency (JWT decode + user lookup + restoring guard)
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
| `routers/diary.py` | `/api/v1/diary` | diary | GET by date, GET list, GET dates (calendar), POST generate |
| `routers/moments.py` | `/api/v1/moments` | moments | GET feed (cursor-based), POST like (toggle), POST comment, GET interactions, POST generate |
| `routers/token_usage.py` | `/api/v1/usage/tokens` | token-usage | GET history, GET summary, POST aggregate |
| `routers/backup.py` | `/api/v1/data` | backup | GET backups, POST restore, POST export, GET download, POST import, GET job status |

## Key Dependencies & Configuration

**Core** (`requirements.txt`):
- `fastapi 0.115.*`, `uvicorn[standard] 0.34.*`, `pydantic-settings 2.7.*`, `email-validator 2.2.*`
- `sqlalchemy[asyncio] 2.0.*`, `asyncpg 0.30.*`, `alembic 1.14.*`, `pgvector 0.3.*`
- `python-jose[cryptography] 3.3.*`, `passlib[bcrypt] 1.7.*`, `bcrypt 4.2.*`, `python-multipart 0.0.*`
- `redis[hiredis] 5.2.*`
- `taskiq 0.11.*`, `taskiq-redis 1.0.*` (async task queue)
- `httpx 0.28.*` (for provider validation)
- `python-magic 0.4.*`, `Pillow 11.*`, `aiofiles 24.*`
- `python-dotenv 1.0.*`

**Settings** (`app/config.py`):
- `DATABASE_URL`, `REDIS_URL`, `SECRET_KEY`
- `JWT_ACCESS_TTL_MINUTES` (15), `JWT_REFRESH_TTL_DAYS` (7), `JWT_ALGORITHM` (HS256)
- `BCRYPT_COST` (12)
- `CORS_ORIGINS`, `STORAGE_PATH`, `MAX_UPLOAD_SIZE_MB` (50)
- `ALLOWED_MIME_PREFIXES` (image/*, video/*, audio/*, pdf, word, text)
- `ENCRYPTION_KEY` (AES-256-GCM for API keys)
- `DEBUG` (false)

## Data Model

### Core Tables

| Model | Table | Description |
|-------|-------|-------------|
| `User` | `users` | id (UUID), email, password_hash, display_name, timezone, status (active/restoring) |
| `AICharacter` | `ai_characters` | Per-user AI persona with embedding_model, embedding_dim, memory toggles |
| `Conversation` | `conversations` | user_id + character_id scoped, title, status (active/archived) |
| `Message` | `messages` | Tree structure (parent_id), role, content, is_active, is_deleted, JSONB metadata, regen_group_id |
| `MessageMedia` | `message_media` | Links messages to media assets with display_order |

### Memory Tables (6 structured tables)

| Model | Table | Type | Description |
|-------|-------|------|-------------|
| `MemoryWorldAnchor` | `memory_world_anchor` | Single-row | World/environment state per character, includes `recent_life_track` |
| `MemoryMentalState` | `memory_mental_state` | Single-row | Character's mental/emotional state |
| `MemoryCharacter` | `memory_characters` | Multi-row | Important people with name, relationship, `recent_dynamics` |
| `MemoryTask` | `memory_tasks` | Multi-row | Tasks/plans with title, status |
| `MemoryChatSummary` | `memory_chat_summaries` | Multi-row | Conversation summaries with source_date |
| `MemoryEvent` | `memory_events` | Multi-row | Scheduled/past events with event_date, title, description |

All memory tables have: `user_id`, `character_id`, `content` (JSONB), `version` (for CAS), timestamps.

### Social Tables

| Model | Table | Description |
|-------|-------|-------------|
| `AIDiaryEntry` | `ai_diary_entries` | AI-generated diary entries per character per date |
| `AIMoment` | `ai_moments` | AI-generated social moments with content, trigger_type, published_at |
| `AIMomentMedia` | `ai_moment_media` | Media attachments for moments |
| `AIMomentInteraction` | `ai_moment_interactions` | Likes and comments with actor_type (user/ai) |

### Supporting Tables

| Model | Table | Description |
|-------|-------|-------------|
| `MemoryVisibilityConfig` | `memory_visibility_config` | Per-character table visibility/order + trigger_mode (always/semantic) |
| `MemoryAuditLog` | `memory_audit_logs` | Change tracking (source: user_manual/ai_auto/ai_auto_discarded) |
| `MediaAsset` | `media_assets` | Uploaded files: path, mime, size, checksum, dimensions |
| `StickerPack` / `Sticker` | `sticker_packs` / `stickers` | User sticker collections with emotion_tags, trigger_keywords |
| `PromptTemplate` / `PromptBlock` | `prompt_templates` / `prompt_blocks` | Template engine: scope, is_active, ordered blocks with priority |
| `TokenUsageLedger` / `TokenUsageDaily` | `token_usage_*` | Per-request token tracking and daily aggregation |
| `AsyncJob` | `async_jobs` | Generic async job management (image_generation, export, import, restore) with retry logic |
| `UserProviderCredential` | `user_provider_credentials` | Encrypted LLM API keys per provider |
| `UserModelProfile` | `user_model_profiles` | Per-task-type model assignment (main_chat, embedding, image_generation, etc.) |
| `ExternalDataSource` | `external_data_sources` | External data integration points |
| `ChatMemoryVector` | `chat_memory_vectors` | pgvector embeddings for RAG retrieval |

## Services Architecture

| Service | File | Responsibility |
|---------|------|----------------|
| **Chat & Streaming** | | |
| `services/chat.py` | Chat | SSE streaming, message persistence, LLM invocation, prompt assembly, RAG recall, sticker resolution, image tag processing, memory writeback enqueue, token usage recording |
| **Memory** | | |
| `services/memory.py` | Memory | CRUD with CAS, audit logging, single-row upsert |
| **Prompt** | | |
| `services/prompt.py` | Prompt | Variable resolution `{{ns.key}}`, block assembly, token budget trimming |
| **Media** | | |
| `services/media.py` | Media | File I/O, MIME validation, checksum, image dimensions |
| **Sticker** | | |
| `services/sticker.py` | Sticker | Keyword matching, `[sticker:keyword]` marker parsing, context injection |
| **Image Generation** | | |
| `services/image_gen.py` | Image Gen | `image###(...)###` tag parsing (NovelAI JSON / Gemini natural language), job creation, execution with retry (max 3), `MediaAsset` storage |
| **Social** | | |
| `services/diary.py` | Diary | AI diary generation for a character+date |
| `services/moments.py` | Moments | Moment publishing, async AI reply to comments |
| **Data** | | |
| `services/backup.py` | Backup | User data export (tar.gz), import (replace mode), restore (async) |
| `services/token_usage.py` | Token Usage | Ledger recording, daily aggregation, usage history/summary queries |
| **Security** | | |
| `services/crypto.py` | Crypto | AES-256-GCM encrypt/decrypt for provider API keys |
| `services/embedding.py` | Embedding | Dimension validation and locking per character |
| **LLM Gateway** | | |
| `services/llm/gateway.py` | LLM Gateway | `ModelPolicy.resolve()` -- maps (user, task_type) to configured adapter; provider capability validation |
| `services/llm/base.py` | LLM Base | Abstract `LLMAdapter` with generate/stream/embed/vision/generate_image + data classes (LLMMessage, UsageInfo, LLMResponse, EmbeddingResponse, ImageResponse) |
| `services/llm/openai_adapter.py` | OpenAI | OpenAI + DeepSeek (via base_url override) |
| `services/llm/gemini_adapter.py` | Gemini | Google Gemini API |
| `services/llm/claude_adapter.py` | Claude | Anthropic Claude API |
| `services/llm/novelai_adapter.py` | NovelAI | NovelAI image generation (image-only provider) |
| **RAG Pipeline** | | |
| `services/rag/chunker.py` | RAG Chunker | Splits conversation turns into TextChunks with metadata |
| `services/rag/embedding.py` | RAG Embedding | embed_text/embed_texts via user's configured provider |
| `services/rag/retriever.py` | RAG Retriever | Cosine similarity search on chat_memory_vectors, format_retrieved_context |
| `services/rag/trigger.py` | RAG Trigger | Keyword-based memory table loading (Chinese + English keywords), `MemoryContext.to_prompt_text()`, visibility config awareness |
| `services/rag/scorer.py` | RAG Scorer | Importance scoring (0.0-1.0) based on emotional intensity, novelty, engagement markers |
| `services/rag/compressor.py` | RAG Compressor | Rolling compression of `recent_life_track` (world anchor) and `recent_dynamics` (characters) via LLM summarization |
| `services/rag/writeback.py` | RAG Writeback | Async TaskIQ task: chunk messages -> embed -> store vectors -> run compression |

## Chat Streaming Flow

The `stream_chat_response` function in `services/chat.py` orchestrates:

1. Create assistant message placeholder, deactivate siblings
2. Yield `message_start` SSE event
3. Resolve LLM adapter via `ModelPolicy.resolve(db, user_id, "main_chat")`
4. Load active prompt template blocks and assemble system prompt
5. If `memory_recall_enabled`: load structured memory (trigger-based) + vector RAG retrieval
6. Inject memory context into system prompt
7. Stream LLM response, yielding `content_chunk` events
8. Post-process: resolve `[sticker:keyword]` markers, process `image###(...)###` tags
9. Execute image generation jobs inline, yielding `image_job` events
10. If `memory_write_enabled`: enqueue async writeback task
11. Record token usage
12. Yield `token_usage` and `done` events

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
| `0008_social` | AI diary + moments + interactions + moment_media |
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
  A: `ModelPolicy.resolve(db, user_id, task_type)` looks up the user's `UserModelProfile` for the given task type, retrieves and decrypts their provider credential, then instantiates the appropriate adapter class. Provider capability is validated (e.g., NovelAI = image-only, Claude = no embedding).

- **Q: How does SSE streaming work?**
  A: The `stream_chat_response` generator yields SSE events: `message_start` -> N x `content_chunk` -> optional `memory_trigger`/`image_job`/`memory_update` -> `token_usage` -> `done` (or `error`). The router wraps it in a `StreamingResponse` with `text/event-stream` content type.

- **Q: How does the RAG pipeline trigger memory loading?**
  A: `services/rag/trigger.py` uses keyword matching (Chinese + English) against the user message to decide which memory tables to load. World anchor and mental state are always loaded. Characters, chat summaries, and events are loaded on keyword match. Tasks are loaded if within token budget. Visibility config (`always`/`semantic` trigger mode) is respected.

- **Q: How does image generation work?**
  A: AI output containing `image###(...)###` tags is parsed by `services/image_gen.py`. JSON payloads route to NovelAI, plain text to Gemini. Tags are replaced with `[generating_image:job_id]` placeholders. Jobs execute inline with retry (max 3 attempts). Generated images are stored as `MediaAsset` and linked via `MessageMedia`.

- **Q: How does async writeback work?**
  A: After a chat response, if the character has `memory_write_enabled`, the system enqueues `memory_writeback_task` via TaskIQ. The task chunks messages, embeds them, stores vectors in `chat_memory_vectors`, and runs rolling compression on memory tables.

- **Q: What happens during user data restore?**
  A: The user's status is set to `restoring`, blocking all write operations via `get_current_user` dependency (409 Conflict for non-GET methods). The restore task runs asynchronously.

## Related Files

```
backend/
  app/
    main.py              # FastAPI app entry (13 routers + /health)
    config.py            # Settings (pydantic-settings)
    db.py                # SQLAlchemy engine + session
    redis.py             # Redis client
    auth.py              # JWT + bcrypt utilities
    deps.py              # get_current_user dependency
    taskiq_broker.py     # TaskIQ ListQueueBroker (Redis)
    models/              # SQLAlchemy ORM models (12 files)
    schemas/             # Pydantic request/response schemas (11 files)
    routers/             # API route handlers (13 domain routers)
    services/            # Business logic
      chat.py            # SSE streaming orchestrator
      memory.py          # Memory CRUD with CAS
      prompt.py          # Template variable resolution
      media.py           # File storage
      sticker.py         # Sticker matching
      image_gen.py       # Image tag parsing + job execution
      diary.py           # AI diary generation
      moments.py         # Moment publishing + AI reply
      backup.py          # Export/import/restore
      token_usage.py     # Usage ledger + aggregation
      crypto.py          # AES-256-GCM
      embedding.py       # Dimension validation
      llm/               # Multi-provider LLM adapters (5 files)
      rag/               # RAG pipeline (7 files)
  alembic/
    versions/            # 12 numbered migrations
  requirements.txt
  Dockerfile
  .dockerignore
```

## Changelog

| Date | Action | Details |
|------|--------|---------|
| 2026-02-10 | Updated | Added 4 new routers (diary, moments, backup, token_usage); documented full RAG pipeline (trigger, scorer, compressor, writeback); image generation service; social tables; chat streaming flow; TaskIQ broker; expanded FAQ |
| 2026-02-09 | Created | Initial scan and documentation |
