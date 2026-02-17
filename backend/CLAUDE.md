[Root](../CLAUDE.md) > **backend**

# Backend Module

BlackBox 后端模块基于 FastAPI，提供认证、会话、记忆、RAG、媒体、
贴纸、模型配置、社交、备份恢复、Token 用量统计、日历等核心能力。

## 模块职责

- 作为前端唯一 API 层，统一提供 `/api/v1/*` 接口
- 聊天回复通过 SSE 流式返回（`text/event-stream`）
- 数据按 `user_id` 隔离，记忆按 `character_id` 进一步隔离
- 异步任务基于 TaskIQ + Redis（记忆写回、备份/恢复等）

## 入口与启动

- 入口：`app/main.py` -- 注册 19 个路由 + 全局异常处理器 (`AppError`)
- 配置：`app/config.py`（`pydantic-settings`，读取 `.env`）
- 数据库：`app/db.py`（SQLAlchemy Async，含 `IDMixin` / `TimestampMixin` / `CreatedAtMixin` / `UserScopedMixin`）
- 认证：`app/auth.py`（JWT 编解码）+ `app/deps.py`（`get_current_user` 依赖注入，含 restoring 状态只读保护）
- Redis：`app/redis.py`
- Task Broker：`app/taskiq_broker.py`

启动命令：

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## 框架层模块

| 文件 | 职责 |
|------|------|
| `app/constants.py` | 集中式 `StrEnum` 常量（UserStatus, ConversationStatus, MessageRole, PromptScope, TaskType, PresetType, LLMProvider, MemoryTable, JobStatus, JobType 等） |
| `app/exceptions.py` | 业务异常层级（`AppError` -> `NotFoundError` / `ConflictError` / `ValidationError` / `ForbiddenError`），由 `main.py` 全局捕获并转为 JSON 响应 |
| `app/shortcuts.py` | 通用资源查询快捷方式（`get_or_404(db, Model, id=..., user_id=...)` / `get_or_404_by(db, Model, **filters)`） |
| `app/schemas/base.py` | Pydantic 基础 Response 模型（`OrmBase` / `TimestampedResponse` / `CreatedOnlyResponse`） |

## 路由清单（当前 19 个）

| 路由文件 | 前缀 | Tag |
|---------|------|-----|
| `routers/admin.py` | `/api/v1/admin` | `admin` |
| `routers/admin_model_presets.py` | `/api/v1/admin/model-presets` | `admin-model-presets` |
| `routers/auth.py` | `/api/v1/auth` | `auth` |
| `routers/backup.py` | `/api/v1/data` | `backup` |
| `routers/calendar.py` | `/api/v1/calendar` | `calendar` |
| `routers/characters.py` | `/api/v1/characters` | `characters` |
| `routers/conversations.py` | `/api/v1/conversations` | `conversations` |
| `routers/diary.py` | `/api/v1/diary` | `diary` |
| `routers/media.py` | `/api/v1/media` | `media` |
| `routers/memory.py` | `/api/v1/memory` | `memory` |
| `routers/model_config.py` | `/api/v1/settings/models` | `model-config` |
| `routers/model_presets.py` | `/api/v1/model-presets` | `model-presets` |
| `routers/moments.py` | `/api/v1/moments` | `moments` |
| `routers/prompt_schemes.py` | `/api/v1/prompt-schemes` | `prompt-schemes` |
| `routers/prompts.py` | `/api/v1/prompts` | `prompts` |
| `routers/providers.py` | `/api/v1/providers/credentials` | `providers` |
| `routers/stickers.py` | `/api/v1/stickers` | `stickers` |
| `routers/token_usage.py` | `/api/v1/usage/tokens` | `token-usage` |
| `routers/user_profiles.py` | `/api/v1/user-profiles` | `user-profiles` |

## 关键依赖

- 核心：`fastapi 0.115`、`uvicorn`、`pydantic-settings`
- 数据：`sqlalchemy[asyncio] 2.0`、`asyncpg`、`alembic 1.14`、`pgvector`
- 认证：`python-jose`、`passlib[bcrypt]`
- 队列：`taskiq`、`taskiq-redis`
- 缓存：`redis[hiredis] 5.2`
- HTTP：`httpx 0.28`（用于 API key 验证等）
- 文件处理：`python-magic`、`Pillow`、`aiofiles`

详见：`requirements.txt`、`requirements-test.txt`。

## 数据模型与迁移

业务模型文件：`app/models/` 共 18 个（不含 `__init__.py`）：

| 模型文件 | 表/类 |
|----------|-------|
| `admin_audit_log.py` | `AdminAuditLog` |
| `ai_character.py` | `AICharacter` |
| `auto_fill_config.py` | `AutoFillConfig`（每角色自动表格填充配置） |
| `calendar.py` | `FestivalPreference` |
| `conversation.py` | `Conversation`, `Message`, `MessageMedia` |
| `media.py` | `MediaAsset`, `StickerPack`, `Sticker` |
| `memory.py` | `MemoryWorldAnchor`, `MemoryMentalState`, `MemoryCharacter`, `MemoryTask`, `MemoryChatSummary`, `MemoryEvent` |
| `memory_config.py` | `MemoryVisibilityConfig`, `MemoryAuditLog` |
| `prompt.py` | `PromptTemplate`, `PromptBlock` |
| `prompt_scheme.py` | `PromptScheme` |
| `provider.py` | `UserProviderCredential`, `UserModelProfile`, `ExternalDataSource`, `ModelPreset` |
| `social.py` | `AIDiaryEntry`, `AIMoment`, `AIMomentMedia`, `AIMomentInteraction` |
| `table_fill_scheme.py` | `TableFillScheme`, `TableFillSchemeBlock` |
| `table_scheme.py` | `TableScheme`（可自定义记忆表结构定义） |
| `token_usage.py` | `TokenUsageLedger`, `TokenUsageDaily`, `AsyncJob` |
| `user.py` | `User` |
| `user_profile.py` | `UserProfile`（用户多 persona 档案） |
| `vector.py` | `ChatMemoryVector` |

迁移文件：`alembic/versions/0001_initial.py`（已从 19 个独立迁移合并为单一初始迁移）。

迁移命令：`alembic upgrade head`

## 核心服务

| 服务文件 | 职责 |
|----------|------|
| `services/admin.py` | 管理面板（用户 CRUD、模型方案 CRUD、统计、审计日志记录） |
| `services/model_preset.py` | 模型方案共享工具函数（preset_type 规范化、推断） |
| `services/chat.py` | 会话编排与 SSE 输出 |
| `services/memory.py` | 记忆 CRUD 与 CAS 更新 |
| `services/character.py` | 角色模板/方案绑定验证（`validate_template_bindings` / `validate_scheme_bindings`） |
| `services/prompt.py` | 提示词模板渲染与管理 |
| `services/prompt_defaults.py` | 默认提示词模板自动创建/自修复/不可变保护（JSON 配置驱动，同 TableFillScheme 默认方案模式） |
| `services/prompt_variables.py` | 提示词变量定义（`VariableDefinition` / `ParameterDefinition`）与异步上下文构建 |
| `services/table_fill.py` | 表格填充（AI 驱动的记忆批量更新），含 `DEFAULT_SCHEME_TEMPERATURE = 0.8` |
| `services/table_scheme.py` | 表格方案管理（可自定义记忆表结构），默认方案 JSON 自动配置 |
| `services/user_profile.py` | 用户档案 CRUD 与默认档案选择，提示词变量上下文加载 |
| `services/provider_validation.py` | API key 验证（支持自定义 base_url 探测） |
| `services/crypto.py` | AES-256-GCM API key 加解密 |
| `services/media.py` | 媒体文件上传与管理 |
| `services/sticker.py` | 贴纸包管理与关键词匹配 |
| `services/diary.py` | 日记生成与管理 |
| `services/moments.py` | 动态生成与社交互动 |
| `services/backup.py` | 导出、导入、恢复 |
| `services/token_usage.py` | 用量记录与聚合 |
| `services/embedding.py` | 嵌入向量生成 |
| `services/image_gen.py` | 图像生成（NovelAI 等） |
| `services/llm/base.py` | LLM 适配器抽象基类 |
| `services/llm/gateway.py` | `ModelPolicy` -- 根据 (user, task_type) 解析 LLM 适配器，支持 ModelPreset |
| `services/llm/openai_adapter.py` | OpenAI / DeepSeek 适配 |
| `services/llm/gemini_adapter.py` | Google Gemini 适配 |
| `services/llm/claude_adapter.py` | Anthropic Claude 适配 |
| `services/llm/novelai_adapter.py` | NovelAI 适配（仅图像生成） |
| `services/rag/*` | RAG 管线：trigger, chunker, embedding, retriever, scorer, compressor, writeback |

## Schema 清单（20 个）

`admin`, `auth`, `backup`, `base`, `calendar`, `character`, `conversation`, `diary`, `media`, `memory`, `model_preset`, `moments`, `prompt`, `prompt_scheme`, `provider`, `sticker`, `table_fill`, `table_scheme`, `token_usage`, `user_profile`

会话 schema (`conversation.py`) 包含分页与批量操作类型：`MessagePage`（游标分页）、`BatchDeleteFromHere`、`BatchDeleteResult`、`BranchSwitch`。

## 测试与质量

- 框架：pytest（`asyncio_mode = "auto"`），覆盖率 `--cov=app`
- 测试目录：`backend/tests/`
- 41 个测试文件，覆盖：
  - **API 路由测试** (19)：admin, admin_model_presets, auth, backup, calendar, characters, conversations (2 个：路由测试 + 消息分页测试), diary, media, memory, model_config, model_presets, moments, prompt_schemes, prompts, providers, stickers, token_usage, user_profiles
  - **单元测试 - 服务** (14)：backup, chat, crypto, diary, media, memory, moments, prompt, prompt_defaults, prompt_variables, sticker, table_fill_coat, table_fill_default_scheme, token_usage
  - **单元测试 - RAG** (4)：chunker, compressor, scorer, trigger
  - **LLM 测试** (2)：gateway, openai_adapter
  - **其他** (2)：auth_utils, settings
- `conftest.py` 提供共享 fixtures

常用命令：

```bash
cd backend
python -m pytest
# 或
make test-backend
```

## 目录概览

```text
backend/
├── app/
│   ├── main.py              # FastAPI 入口 + 全局异常处理
│   ├── config.py            # pydantic-settings 配置
│   ├── constants.py         # StrEnum 集中常量
│   ├── exceptions.py        # 业务异常层级
│   ├── shortcuts.py         # get_or_404 通用查询
│   ├── db.py                # SQLAlchemy async + 模型 Mixins
│   ├── deps.py              # FastAPI 依赖注入
│   ├── auth.py              # JWT 工具
│   ├── redis.py             # Redis 连接
│   ├── taskiq_broker.py     # TaskIQ broker
│   ├── models/ (18)         # SQLAlchemy ORM 模型
│   ├── routers/ (19)        # API 路由
│   ├── schemas/ (20)        # Pydantic 请求/响应模型
│   └── services/ (34)       # 业务逻辑 (21 root + 6 LLM + 7 RAG)
├── alembic/versions/        # 数据库迁移（1 个合并迁移）
├── tests/ (41)              # pytest 测试
├── requirements.txt
├── requirements-test.txt
├── pyproject.toml
└── Dockerfile
```

## Changelog

| Date | Action | Details |
|------|--------|---------|
| 2026-02-15 | Updated | 重大更新：+2 路由（admin, user_profiles → 18 总计）、+4 模型（admin_audit_log, auto_fill_config, table_scheme, user_profile → 18 总计）、+3 schema（admin, table_scheme, user_profile → 20 总计）、+4 服务（admin, prompt_variables, table_scheme, user_profile → 33 总计）、+3 测试（→ 40 总计）；新增功能：管理面板（审计日志、用户管理、统计）、用户档案系统、表格方案管理、提示词变量系统 |
| 2026-02-14 | Updated | 增量更新：新增服务 `prompt_defaults.py`（默认提示词模板自动创建/自修复）；conversation schema 新增 `MessagePage`/`BatchDeleteFromHere`/`BatchDeleteResult`/`BranchSwitch`；`table_fill.py` 提取 `DEFAULT_SCHEME_TEMPERATURE` 常量；测试更新至 37 个文件（API +1 conversations 分页测试, Services +2 prompt_defaults + table_fill_default_scheme）；服务总数更新为 29 |
| 2026-02-12 | Updated | 全量重扫：更新至 16 路由（新增 calendar）、14 模型文件（新增 calendar, table_fill_scheme）、17 schema 文件（新增 base, calendar, model_preset, prompt_scheme, table_fill）；记录新增框架层模块（constants.py, exceptions.py, shortcuts.py, schemas/base.py, services/character.py, services/provider_validation.py）；迁移已合并为单一 0001_initial.py；补充完整测试覆盖统计 |
| 2026-02-11 | Updated | 同步到最新代码状态：15 路由、13 模型文件、17 迁移；补充 model-presets 与 prompt-schemes；修正测试现状为已配置 pytest |
| 2026-02-10 | Updated | 补充社交、备份、Token 统计、RAG 与任务队列文档 |
| 2026-02-09 | Created | 初始扫描与文档建立 |
