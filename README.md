# BlackBox

[English](README.en.md)

BlackBox 是一个面向长期对话的 AI 伴侣应用，集成了多模型网关、
结构化记忆、RAG 检索、流式聊天、贴纸系统、提示词模板、
日历纪念日、聊天记录导入、后台管理、AI 日记和 AI 动态等能力。

## 核心能力

- 多模型网关：统一接入 OpenAI、DeepSeek、Gemini、Claude、NovelAI
- 结构化记忆：六表记忆模型，支持 CAS 冲突处理和审计日志
- RAG 管线：基于 pgvector 的语义检索、重要度评分和滚动压缩
- 流式聊天：SSE 实时输出，支持分支会话与消息重生成
- 聊天记录导入：支持 SillyTavern JSONL 与 LobeHub JSON 导入
- 贴纸系统：自定义贴纸包，支持 `[sticker:keyword]` 自动匹配
- 提示词引擎：模板/块管理、Prompt Scheme、`{{namespace.key}}` 变量注入
- 日历纪念日：角色月历视图与周年纪念日配置
- 后台管理：用户管理、审计日志、全局模型预设
- 用户档案：多档案管理与默认档案切换
- AI 日记与动态：从上下文自动生成日记和社交内容
- 图像生成：NovelAI/Gemini 图像能力接入聊天流程
- 异步任务：Rust worker 负责导入导出、记忆重建、备份、恢复与维护任务；Python TaskIQ 仅保留为显式回滚通道
- Token 统计：请求级账本、按日聚合和历史图表

## 架构概览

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

| 层 | 技术栈 |
| --- | --- |
| 前端 | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS 4, Zustand, shadcn/ui |
| 后端 | Rust workspace（`api-shell`、workers、`provider-gateway`、`memory-rag`、`runtime-kernel`）；Python/FastAPI 仅保留迁移、Alembic 与显式回滚面 |
| 数据库 | PostgreSQL 16 + pgvector |
| 缓存 | Redis 7 |
| 鉴权 | JWT (HS256) + Access/Refresh 轮换 |

## 快速开始

### 先决条件

- Docker + Docker Compose v2
- 本地开发额外需要：Rust 工具链、Python 3.12+（Alembic/测试/回滚工具）、Node.js 20+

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
docker compose up -d

# 5) 验证服务
docker compose ps
curl http://localhost:3000/healthz
curl http://localhost:3000/api/v1/auth/register-status
```

启动后默认地址：

- 前端 / 网关：http://localhost:3000
- API 入口：http://localhost:3000/api
- Rust API：compose 内部服务 `blackbox-rust-api:8080`；本地 `make dev` 时为 `http://localhost:8080`
- Swagger：默认 Rust 运行时不提供 FastAPI Swagger；Python 回滚 API 单独启动后可访问 `http://localhost:8000/docs`

### 本地开发

默认开发栈已经切到 Rust：`make dev` 会启动 Postgres、Redis、Alembic 迁移、Rust API、Rust workers 和前端；不会启动 Python `uvicorn` 或 TaskIQ。

```bash
# 1) 首次安装依赖并生成本地 env 文件
make dev-setup

# 2) 启动完整 Rust 开发栈
make dev
```

默认地址：

- 前端：`http://localhost:3000`
- Rust API：`http://localhost:8080`
- 前端 `/api/*` 代理：默认指向 Rust API（`BACKEND_ORIGIN=http://127.0.0.1:8080`）

单独启动某一层时可使用：

```bash
make dev-infra      # Postgres + Redis
make dev-migrate    # Alembic 迁移（Python 工具链保留为 schema migration truth）
make dev-rust-api
make dev-rust-memory-writeback-worker
make dev-rust-memory-rebuild-worker
make dev-rust-export-worker
make dev-rust-backup-worker
make dev-rust-restore-worker
make dev-rust-maintenance-worker
make dev-frontend
```

Python 回滚入口仍保留但不属于默认运行路径：

```bash
make dev-backend    # Python FastAPI rollback API
make dev-worker     # Python TaskIQ rollback worker
make dev-scheduler  # Python TaskIQ rollback scheduler
```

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
- `E2E_LLM_MODEL`
- `E2E_EMBEDDING_MODEL`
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

### macOS 开发脚本

当前仓库也提供了适配 macOS 的启动 / 停止脚本：

```bash
chmod +x scripts/dev-start-mac.sh scripts/dev-stop-mac.sh
./scripts/dev-start-mac.sh
./scripts/dev-stop-mac.sh
```

脚本会复用仓库现有的 `make dev-*` 目标，并自动完成：

- 检查 `docker`、`python3`、`npm`、`make`
- 缺失依赖时执行 `make dev-setup`
- 同步 `.env.dev` 到 `backend/.env`
- 启动 Postgres / Redis、执行 Alembic 迁移
- 拉起 Rust API、Rust workers、frontend（不启动 Python `uvicorn` / TaskIQ）

运行日志会写入 `.zcf/run/`。

## 环境变量

| 变量 | 默认值 | 必填 | 说明 |
| --- | --- | --- | --- |
| `DATABASE_URL` | `postgresql+asyncpg://blackbox:blackbox@postgres:5432/blackbox` | 是 | PostgreSQL 连接串 |
| `REDIS_URL` | `redis://redis:6379/0` | 是 | Redis 连接串 |
| `SECRET_KEY` | `change-me-to-a-random-64-char-string` | 是 | JWT 签名密钥 |
| `POSTGRES_DB` | `blackbox` | 否 | 数据库名 |
| `POSTGRES_USER` | `blackbox` | 否 | 数据库用户 |
| `POSTGRES_PASSWORD` | `blackbox` | 是 | 数据库密码 |
| `POSTGRES_PORT` | `5432` | 否 | PostgreSQL 对外映射端口 |
| `REDIS_PORT` | `6379` | 否 | Redis 对外映射端口 |
| `STORAGE_PATH` | `/app/storage` | 否 | 媒体与导入导出文件存储路径 |
| `CORS_ORIGINS` | `["http://localhost:3000"]` | 否 | 允许跨域来源（JSON 数组） |
| `ENCRYPTION_KEY` | 空 | 是 | API Key 加密密钥（Base64 编码 32 字节） |
| `NEXT_PUBLIC_API_URL` | `/api` | 否 | 前端 API 基础路径（默认走 `/api` 代理） |
| `BACKEND_PORT` | `8000` | 否 | Python rollback API 容器端口；默认生产入口不映射该端口 |
| `RUST_API_PORT` | `8080` | 否 | Rust API 主机端口 |
| `DEFAULT_API_UPSTREAM` | `blackbox-rust-api:8080` / `127.0.0.1:8080` | 否 | 默认 `/api` 上游，生产/开发模板均指向 Rust API |
| `RUST_RUNTIME_MODE` | `candidate_write` | 否 | Rust API/worker 运行模式 |
| `BACKEND_ORIGIN` | `http://127.0.0.1:8080` | 否 | 前端开发代理上游 |
| `FRONTEND_PORT` | `3000` | 否 | 前端主机端口 |
| `ADMIN_EMAIL` | 未设置 | 否 | 启动时自动提升为管理员的邮箱 |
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
| Admin | `/admin` | 管理员用户管理、审计日志、统计信息 |
| Admin Model Presets | `/admin/model-presets` | 全局模型预设增删改查、校验与解密 |
| User Profiles | `/user-profiles` | 用户档案 CRUD、默认档案切换 |
| Characters | `/characters` | 角色 CRUD、记忆开关 |
| Conversations | `/conversations` | 会话 CRUD、SSE 聊天、分支、重生成、编辑、历史导入 |
| Memory | `/memory` | 记忆 CRUD、AI CAS、可见性、表格方案/填充、重建任务 |
| Media | `/media` | 上传、列表、访问、删除 |
| Stickers | `/stickers` | 贴纸包与贴纸管理、搜索、关键词匹配 |
| Providers | `/providers/credentials` | 模型供应商凭据管理与校验 |
| Model Config | `/settings/models` | 任务级模型分配 |
| Model Presets | `/model-presets` | 全局模型预设只读与可用性校验 |
| Prompt Schemes | `/prompt-schemes` | Prompt Scheme CRUD 与角色绑定关系 |
| Prompts | `/prompts` | 模板与块管理、排序、渲染预览 |
| Calendar | `/calendar` | 月历视图、纪念日 CRUD、节日偏好 |
| Diary | `/social` | 以社交页内标签形式提供日记列表、按日查询与生成 |
| Moments | `/social` | 以社交页内标签形式提供动态流、生成、点赞与评论 |
| Token Usage | `/usage/tokens` | 用量历史与汇总 |
| Backup / Export / Restore / Import | `/data` | 公共入口经 Rust/gateway 路由；Python 仅作为显式回滚/兼容工具面 |

## 项目结构

```text
blackbox/
├── rust/                     # 默认后端运行时（API shell、workers、provider gateway、memory-rag）
│   ├── Cargo.toml
│   └── crates/
├── backend/                  # Python 迁移/测试/回滚工具面
│   ├── app/                  # FastAPI compatibility / rollback surfaces
│   ├── tests/                # pytest 合约、审计与迁移守护测试
│   ├── alembic/              # 数据库迁移
│   └── requirements.txt
├── frontend/                 # Next.js 前端
│   ├── src/
│   │   ├── app/              # 路由页面
│   │   ├── components/       # UI 组件
│   │   ├── hooks/            # 自定义 Hook
│   │   ├── stores/           # Zustand 状态
│   │   └── lib/              # API/SSE/工具库
│   ├── tests/                # 前端 Vitest 测试
│   └── package.json
├── e2e/                      # Playwright E2E 测试
├── tests/                    # 跨模块冒烟与性能脚本
├── scripts/                  # 开发、迁移、审计与 Rust cutover materializer 脚本
├── docker-compose.yml        # 生产编排
├── docker-compose.dev.yml    # 开发基础设施
├── Makefile                  # 跨平台开发与测试命令
├── .env.example              # 生产环境模板
├── .env.dev.example          # 开发环境模板
└── storage/                  # 运行时存储
```

## 测试

### 单元与集成测试

```bash
# 后端测试
cd backend
.venv/Scripts/activate
python -m pytest

# 前端测试
cd frontend
npm test

# E2E（Playwright）
cd e2e
npx playwright test
```

### 端到端冒烟测试

```bash
cd backend
.venv/Scripts/activate
python ../tests/e2e_smoke_test.py --base-url http://localhost:8080

# 跳过依赖 LLM 的场景
python ../tests/e2e_smoke_test.py --skip-llm
```

### 性能基准

```bash
python ../tests/perf_benchmark.py --base-url http://localhost:8080 --iterations 10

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
