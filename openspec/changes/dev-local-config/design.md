# Design: Local Development Environment Configuration

## Architecture Overview

```
Host Machine (Developer Workstation)
├── Docker (infrastructure only)
│   ├── postgres (pgvector/pgvector:pg16) → localhost:5432
│   └── redis (redis:7-alpine) → localhost:6379
├── Backend (native Python)
│   ├── .venv/ (virtual environment)
│   ├── uvicorn --reload → localhost:8000
│   └── reads .env (copied from .env.dev)
└── Frontend (native Node.js)
    ├── node_modules/
    ├── next dev → localhost:3000
    ├── reads frontend/.env.local
    └── rewrites /api/* → localhost:8000/*
```

## Technical Decisions

### D1: Docker Compose 项目隔离

**决策**: `docker-compose.dev.yml` 使用 `name: blackbox-dev` 项目名。

**原因**: 生产 `docker-compose.yml` 默认项目名为目录名 `blackbox`，命名卷前缀为 `blackbox_pgdata`。dev 使用不同项目名后卷前缀为 `blackbox-dev_pgdata`，数据完全隔离。

**实现**:
```yaml
name: blackbox-dev
services:
  postgres:
    image: pgvector/pgvector:pg16
    # ... 同生产版本的 image/env/healthcheck
  redis:
    image: redis:7-alpine
    # ...
```

### D2: 环境变量文件分层

```
.env.example     ← 生产模板（已有，Docker 内部服务名）
.env.dev         ← 本地开发模板（新建，localhost 连接）
.env             ← 运行时配置（.gitignore 忽略，由 dev-setup 从 .env.dev 复制）
frontend/.env.local  ← 前端开发专用（新建，NEXT_PUBLIC_ 变量）
```

**关键差异**:
| 变量 | .env.example (prod) | .env.dev (local) |
|---|---|---|
| DATABASE_URL | `...@postgres:5432/...` | `...@localhost:5432/...` |
| REDIS_URL | `redis://redis:6379/0` | `redis://localhost:6379/0` |
| STORAGE_PATH | `/app/storage` | `./storage` |
| DEBUG | `false` (implicit) | `true` |

### D3: Next.js API 代理

**决策**: 在 `next.config.ts` 添加 `rewrites` 规则，仅在开发模式生效。

**实现**:
```typescript
const nextConfig: NextConfig = {
  output: "standalone",
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: "http://localhost:8000/:path*",
      },
    ];
  },
};
```

**注意**: rewrites 在 `next build` + standalone 模式下也会被包含，但生产环境中 `API_URL` 环境变量（Docker 内部通信）优先于客户端代理。后续如需区分环境，可通过 `process.env.NODE_ENV` 条件判断。当前阶段前端仅有 boilerplate 代码，无实际 API 调用，先保持简单。

### D4: Makefile 跨平台 Python 路径

**决策**: 使用 OS 检测自动选择 venv python 路径。

**实现**:
```makefile
ifeq ($(OS),Windows_NT)
  VENV_PY := backend/.venv/Scripts/python.exe
else
  VENV_PY := backend/.venv/bin/python
endif
```

**原因**: `source activate` 在 Make 的每行独立 shell 中不可靠；直接调用 venv 内的 python 解释器最稳定。

### D5: dev-migrate 等待机制

**决策**: 使用简单的轮询检查 Postgres 就绪状态。

**实现**: Makefile target 中循环调用 `docker compose exec postgres pg_isready`，最多等待 30 秒，然后执行 `alembic upgrade head`。

## 文件变更详细规格

### docker-compose.dev.yml（新建）

- `name: blackbox-dev`
- services: `postgres`（完全复制自 docker-compose.yml 的 image/environment/ports/healthcheck，volumes 使用 `pgdata`）+ `redis`（同理）
- volumes: `pgdata`, `redisdata`
- 不包含 backend/frontend 服务

### .env.dev（新建）

- 基于 `.env.example` 的完整副本
- 修改 DATABASE_URL 主机 `postgres` → `localhost`
- 修改 REDIS_URL 主机 `redis` → `localhost`
- 修改 STORAGE_PATH `/app/storage` → `./storage`
- 添加 `DEBUG=true`

### frontend/.env.local（新建）

```
NEXT_PUBLIC_API_URL=http://localhost:3000/api
```

### frontend/next.config.ts（修改）

- 添加 `async rewrites()` 配置
- 保留 `output: "standalone"`

### Makefile（新建）

共 9 个 targets（详见 tasks.md）

### .gitignore（修改）

- 在 `!.env.example` 后添加 `!.env.dev`
