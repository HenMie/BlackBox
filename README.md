# BlackBox

[English](README.en.md)

BlackBox 是一个面向长期对话的 AI 伴侣应用，集成了多模型网关、
结构化记忆、RAG 检索、流式聊天、贴纸系统、提示词模板、
AI 日记和 AI 动态等能力。

## 核心能力

- 多模型网关：统一接入 OpenAI、DeepSeek、Gemini、Claude、NovelAI
- 结构化记忆：六表记忆模型，支持 CAS 冲突处理和审计日志
- RAG 管线：基于 pgvector 的语义检索、重要度评分和滚动压缩
- 流式聊天：SSE 实时输出，支持分支会话与消息重生成
- 贴纸系统：自定义贴纸包，支持 `[sticker:keyword]` 自动匹配
- 提示词引擎：拖拽模板编辑器 + `{{namespace.key}}` 变量注入
- AI 日记与动态：从上下文自动生成日记和社交内容
- 图像生成：NovelAI/Gemini 图像能力接入聊天流程
- Token 统计：请求级账本、按日聚合和历史图表

## 架构概览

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

| 层 | 技术栈 |
| --- | --- |
| 前端 | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS 4, Zustand, shadcn/ui |
| 后端 | Python 3.12, FastAPI, SQLAlchemy 2.0 (async), Pydantic v2 |
| 数据库 | PostgreSQL 16 + pgvector |
| 缓存 | Redis 7 |
| 鉴权 | JWT (HS256) + Access/Refresh 轮换 |

## 快速开始

### 先决条件

- Docker + Docker Compose v2
- 本地开发额外需要：Python 3.12+、Node.js 20+

### 生产部署（Docker Compose）

```bash
# 1) 克隆仓库
git clone <repo-url> blackbox && cd blackbox

# 2) 生成环境文件
cp .env.example .env

# 3) 编辑 .env，至少设置：
#    SECRET_KEY（随机 64 位字符串）
#    POSTGRES_PASSWORD（强密码）
#    ENCRYPTION_KEY（按 .env.example 指令生成）

# 4) 启动服务
docker compose up -d --build

# 5) 验证服务
docker compose ps
curl http://localhost:8000/health
```

启动后默认地址：

- 前端：http://localhost:3000
- 后端 API：http://localhost:8000
- Swagger：http://localhost:8000/docs

### 本地开发

```bash
# 1) 启动基础设施（PostgreSQL + Redis）
docker compose -f docker-compose.dev.yml up -d

# 2) 启动后端
cd backend
python -m venv .venv
# Windows
.venv/Scripts/activate
# Linux/macOS
source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000

# 3) 启动前端（新终端）
cd frontend
npm install
npm run dev
```

前端默认运行在 `http://localhost:3000`，并代理 `/api/*` 到后端。

### 环境文件策略

运行时仅使用两份环境文件：

- `.env`：生产环境
- `.env.dev`：开发/测试环境

对应模板：

- `.env.example` -> `.env`
- `.env.dev.example` -> `.env.dev`

```bash
cp .env.example .env
cp .env.dev.example .env.dev
```

E2E 图像生成链路常用变量（写入 `.env.dev`）：

- `E2E_LLM_BASE_URL`
- `E2E_LLM_API_KEY`
- `E2E_NOVELAI_API_KEY`

### Windows 开发脚本

推荐使用统一编排脚本：

```powershell
pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/dev-orchestrator.ps1 Doctor
pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/dev-orchestrator.ps1 Rebuild
pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/dev-orchestrator.ps1 Start
```

常用动作：

- `Start`：启动开发环境
- `Stop`：停止开发环境
- `Status`：查看运行状态
- `Rebuild`：清理并重建
- `Doctor`：诊断依赖、端口和 Docker 健康状态

## 环境变量

| 变量 | 默认值 | 必填 | 说明 |
| --- | --- | --- | --- |
| `DATABASE_URL` | `postgresql+asyncpg://blackbox:blackbox@postgres:5432/blackbox` | 是 | PostgreSQL 连接串 |
| `REDIS_URL` | `redis://redis:6379/0` | 是 | Redis 连接串 |
| `SECRET_KEY` | `change-me-in-production` | 是 | JWT 签名密钥 |
| `POSTGRES_DB` | `blackbox` | 否 | 数据库名 |
| `POSTGRES_USER` | `blackbox` | 否 | 数据库用户 |
| `POSTGRES_PASSWORD` | `blackbox` | 是 | 数据库密码 |
| `ENCRYPTION_KEY` | 空 | 是 | API Key 加密密钥（Base64 编码 32 字节） |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | 否 | 前端构建期注入的后端地址 |
| `BACKEND_PORT` | `8000` | 否 | 后端主机端口 |
| `FRONTEND_PORT` | `3000` | 否 | 前端主机端口 |
| `JWT_ACCESS_TTL_MINUTES` | `15` | 否 | Access Token 过期时间（分钟） |
| `JWT_REFRESH_TTL_DAYS` | `7` | 否 | Refresh Token 过期时间（天） |

生成 `ENCRYPTION_KEY` 示例：

```bash
python -c "import base64,os; print(base64.b64encode(os.urandom(32)).decode())"
```

## API 概览

统一前缀：`/api/v1/`，鉴权方式：
`Authorization: Bearer <token>`。

| 领域 | 路由前缀 | 主要能力 |
| --- | --- | --- |
| Auth | `/auth` | 注册、登录、刷新 Token |
| Characters | `/characters` | 角色 CRUD、记忆开关 |
| Conversations | `/conversations` | 会话 CRUD、SSE 聊天、分支、重生成、编辑 |
| Memory | `/memory` | 记忆 CRUD、AI CAS 更新、可见性配置 |
| Media | `/media` | 上传、列表、访问、删除 |
| Stickers | `/stickers` | 贴纸包与贴纸管理、搜索、关键词匹配 |
| Providers | `/providers/credentials` | 模型供应商凭据管理与校验 |
| Model Config | `/settings/models` | 任务级模型分配 |
| Prompts | `/prompts` | 模板与块管理、排序、渲染预览 |
| Diary | `/diary` | 列表、按日查询、生成 |
| Moments | `/moments` | 动态流、生成、点赞、评论 |
| Token Usage | `/usage/tokens` | 用量历史与汇总 |
| Backup | `/data` | 导入、导出、备份列表 |

## 项目结构

```text
blackbox/
├── backend/                  # FastAPI 后端
│   ├── app/
│   │   ├── main.py           # 应用入口
│   │   ├── config.py         # 配置管理
│   │   ├── models/           # SQLAlchemy ORM
│   │   ├── schemas/          # Pydantic Schema
│   │   ├── routers/          # API 路由
│   │   ├── services/         # 业务逻辑
│   │   │   ├── llm/          # 多模型适配层
│   │   │   └── rag/          # RAG 检索链路
│   │   └── deps.py           # 依赖注入
│   ├── alembic/              # 数据库迁移
│   └── requirements.txt
├── frontend/                 # Next.js 前端
│   ├── src/
│   │   ├── app/              # 路由页面
│   │   ├── components/       # UI 组件
│   │   ├── hooks/            # 自定义 Hook
│   │   ├── stores/           # Zustand 状态
│   │   └── lib/              # 工具库
│   └── package.json
├── tests/                    # 集成与性能测试
├── docker-compose.yml        # 生产编排
├── docker-compose.dev.yml    # 开发基础设施
├── .env.example              # 生产环境模板
├── .env.dev.example          # 开发环境模板
└── storage/                  # 运行时存储
```

## 测试

### 端到端冒烟测试

```bash
cd backend
.venv/Scripts/activate
python ../tests/e2e_smoke_test.py --base-url http://localhost:8000

# 跳过依赖 LLM 的场景
python ../tests/e2e_smoke_test.py --skip-llm
```

### 性能基准

```bash
python ../tests/perf_benchmark.py --base-url http://localhost:8000 --iterations 10

# 跳过 SSE 指标
python ../tests/perf_benchmark.py --skip-llm
```

## 数据库迁移

```bash
cd backend
alembic upgrade head
alembic downgrade -1
alembic revision -m "desc"
```

## LLM 供应商配置

1. 打开 Web 设置页面。
2. 添加供应商 API Key（OpenAI / DeepSeek / Gemini / Claude / NovelAI）。
3. 按任务类型分配模型（如 `main_chat`、`embedding`、`image_generation`）。
4. 保存后开始对话。

API Key 在存储层使用 AES-256-GCM 加密。

## 许可证

本项目为专有软件（Proprietary）。
