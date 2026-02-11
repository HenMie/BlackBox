[Root](../CLAUDE.md) > **backend**

# Backend Module

BlackBox 后端模块基于 FastAPI，提供认证、会话、记忆、RAG、媒体、
贴纸、模型配置、社交、备份恢复、Token 用量统计等核心能力。

## 🎯 模块职责

- 作为前端唯一 API 层，统一提供 `/api/v1/*` 接口
- 聊天回复通过 SSE 流式返回（`text/event-stream`）
- 数据按 `user_id` 隔离，记忆按 `character_id` 进一步隔离
- 异步任务基于 TaskIQ + Redis（记忆写回、备份/恢复等）

## 🚀 入口与启动

- 入口：`app/main.py`
- 配置：`app/config.py`（`pydantic-settings`，读取 `.env`）
- 数据库：`app/db.py`（SQLAlchemy Async）
- Redis：`app/redis.py`
- Task Broker：`app/taskiq_broker.py`

启动命令：

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## 🧭 路由清单（当前 15 个）

| 路由文件 | 前缀 | Tag |
|---------|------|-----|
| `routers/auth.py` | `/api/v1/auth` | `auth` |
| `routers/backup.py` | `/api/v1/data` | `backup` |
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

## 🧱 关键依赖

- 核心：`fastapi`、`uvicorn`、`pydantic-settings`
- 数据：`sqlalchemy[asyncio]`、`asyncpg`、`alembic`、`pgvector`
- 认证：`python-jose`、`passlib[bcrypt]`
- 队列：`taskiq`、`taskiq-redis`
- 缓存：`redis[hiredis]`
- 文件处理：`python-magic`、`Pillow`、`aiofiles`

详见：`requirements.txt`、`requirements-test.txt`。

## 📦 数据与迁移

- 业务模型文件：`app/models` 共 13 个（不含 `__init__.py`）
- 迁移文件：`alembic/versions` 共 17 个
- 迁移命令：`alembic upgrade head`

## 🧠 核心服务

- `services/chat.py`：会话编排与 SSE 输出
- `services/memory.py`：记忆 CRUD 与 CAS 更新
- `services/rag/*`：触发、检索、评分、压缩、写回
- `services/llm/*`：OpenAI/Gemini/Claude/NovelAI 适配
- `services/backup.py`：导出、导入、恢复
- `services/diary.py`、`services/moments.py`：社交能力
- `services/token_usage.py`：用量记录与聚合

## 🧪 测试与质量

- 已配置 pytest：`backend/pyproject.toml`
- 测试目录：`backend/tests`
- 覆盖 API、服务层、RAG、LLM 网关等

常用命令：

```bash
cd backend
python -m pytest
```

或在仓库根目录：

```bash
make test-backend
```

## 📁 目录概览（简版）

```text
backend/
├── app/
│   ├── main.py
│   ├── config.py
│   ├── db.py
│   ├── deps.py
│   ├── taskiq_broker.py
│   ├── models/
│   ├── routers/
│   ├── schemas/
│   └── services/
├── alembic/versions/
├── tests/
├── requirements.txt
├── requirements-test.txt
└── pyproject.toml
```

## Changelog

| Date | Action | Details |
|------|--------|---------|
| 2026-02-11 | Updated | 同步到最新代码状态：15 路由、13 模型文件、17 迁移；补充 `model-presets` 与 `prompt-schemes`；修正测试现状为已配置 pytest |
| 2026-02-10 | Updated | 补充社交、备份、Token 统计、RAG 与任务队列文档 |
| 2026-02-09 | Created | 初始扫描与文档建立 |
