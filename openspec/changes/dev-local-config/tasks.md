# Tasks: Local Development Environment Configuration

## 执行顺序

所有任务按序编号，零决策——每个步骤的完整内容已在 design.md 和下方精确指定。

---

### Task 1: 创建 docker-compose.dev.yml

**文件**: `docker-compose.dev.yml`（项目根目录，新建）

**完整内容**:
```yaml
name: blackbox-dev

services:
  postgres:
    image: pgvector/pgvector:pg16
    environment:
      POSTGRES_DB: ${POSTGRES_DB:-blackbox}
      POSTGRES_USER: ${POSTGRES_USER:-blackbox}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:-blackbox}
    ports:
      - "${POSTGRES_PORT:-5432}:5432"
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER:-blackbox}"]
      interval: 5s
      timeout: 3s
      retries: 5

  redis:
    image: redis:7-alpine
    ports:
      - "${REDIS_PORT:-6379}:6379"
    volumes:
      - redisdata:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

volumes:
  pgdata:
  redisdata:
```

**验证**: `docker compose -f docker-compose.dev.yml config` 无报错，且仅有 2 个服务。

---

### Task 2: 创建 .env.dev

**文件**: `.env.dev`（项目根目录，新建）

**完整内容**:
```env
# ─── Database ───
DATABASE_URL=postgresql+asyncpg://blackbox:blackbox@localhost:5432/blackbox
POSTGRES_DB=blackbox
POSTGRES_USER=blackbox
POSTGRES_PASSWORD=blackbox
POSTGRES_PORT=5432

# ─── Redis ───
REDIS_URL=redis://localhost:6379/0
REDIS_PORT=6379

# ─── Auth ───
SECRET_KEY=dev-only-not-for-production
JWT_ACCESS_TTL_MINUTES=15
JWT_REFRESH_TTL_DAYS=7

# ─── Storage ───
STORAGE_PATH=./storage

# ─── Ports ───
BACKEND_PORT=8000
FRONTEND_PORT=3000

# ─── Frontend ───
NEXT_PUBLIC_API_URL=http://localhost:3000/api

# ─── CORS ───
CORS_ORIGINS=["http://localhost:3000"]

# ─── Debug ───
DEBUG=true

# ─── LLM Providers (Phase 6) ───
# OPENAI_API_KEY=
# GEMINI_API_KEY=
# CLAUDE_API_KEY=
# NOVELAI_API_KEY=

# ─── Encryption Key for Provider Credentials ───
# CREDENTIAL_ENCRYPTION_KEY=
```

**验证**: 与 `.env.example` 逐行对比，确认仅 DATABASE_URL 主机、REDIS_URL 主机、STORAGE_PATH、DEBUG、SECRET_KEY 有差异。

---

### Task 3: 创建 frontend/.env.local

**文件**: `frontend/.env.local`（新建）

**完整内容**:
```env
NEXT_PUBLIC_API_URL=http://localhost:3000/api
```

**验证**: 文件存在且仅含一行。

---

### Task 4: 修改 frontend/next.config.ts

**文件**: `frontend/next.config.ts`（修改）

**变更**: 将整个文件替换为:
```typescript
import type { NextConfig } from "next";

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

export default nextConfig;
```

**验证**: `output: "standalone"` 保留，`rewrites` 函数存在。

---

### Task 5: 修改 .gitignore

**文件**: `.gitignore`（修改）

**变更**: 在 `!.env.example` 行之后添加 `!.env.dev`

**变更前**:
```
!.env.example
```

**变更后**:
```
!.env.example
!.env.dev
```

**验证**: `git check-ignore .env.dev` 应返回空（即不被忽略）。

---

### Task 6: 创建 Makefile

**文件**: `Makefile`（项目根目录，新建）

**完整内容**:
```makefile
.PHONY: help dev dev-infra dev-infra-down dev-infra-reset dev-backend dev-frontend dev-setup dev-migrate

# ─── OS Detection ───
ifeq ($(OS),Windows_NT)
  VENV_PY := backend/.venv/Scripts/python.exe
  VENV_PIP := backend/.venv/Scripts/pip.exe
else
  VENV_PY := backend/.venv/bin/python
  VENV_PIP := backend/.venv/bin/pip
endif

COMPOSE_DEV := docker compose -f docker-compose.dev.yml

# ─── Default Target ───
help: ## Show this help
	@echo ""
	@echo "BlackBox Development Commands"
	@echo "============================="
	@echo ""
	@echo "  make dev-setup      First-time setup (venv, deps, env files)"
	@echo "  make dev            Start full dev stack (infra + backend + frontend)"
	@echo "  make dev-infra      Start Docker infra (Postgres + Redis)"
	@echo "  make dev-infra-down Stop Docker infra"
	@echo "  make dev-infra-reset Stop Docker infra and delete data volumes"
	@echo "  make dev-backend    Start backend with hot-reload"
	@echo "  make dev-frontend   Start frontend with hot-reload"
	@echo "  make dev-migrate    Run database migrations"
	@echo ""
	@echo "Prerequisites:"
	@echo "  - Python 3.12+    https://www.python.org/downloads/"
	@echo "  - Node.js 20+     https://nodejs.org/"
	@echo "  - Docker Desktop   https://www.docker.com/products/docker-desktop"
	@echo "  - GNU Make (Windows: choco install make / scoop install make)"
	@echo ""

# ─── First-Time Setup ───
dev-setup: ## First-time project setup
	@echo "[1/5] Creating Python virtual environment..."
	python -m venv backend/.venv
	@echo "[2/5] Installing Python dependencies..."
	$(VENV_PIP) install -r backend/requirements.txt
	@echo "[3/5] Installing Node.js dependencies..."
	cd frontend && npm install
	@echo "[4/5] Setting up environment files..."
	@if [ ! -f .env ]; then cp .env.dev .env && echo "  Copied .env.dev -> .env"; else echo "  .env already exists, skipping"; fi
	@echo "[5/5] Creating storage directory..."
	@mkdir -p storage
	@echo ""
	@echo "Setup complete! Run 'make dev' to start developing."

# ─── Infrastructure ───
dev-infra: ## Start Postgres + Redis in Docker
	$(COMPOSE_DEV) up -d
	@echo "Infra running. Postgres :5432, Redis :6379"

dev-infra-down: ## Stop Docker infra
	$(COMPOSE_DEV) down

dev-infra-reset: ## Stop Docker infra and delete volumes
	$(COMPOSE_DEV) down -v
	@echo "Infra stopped and volumes deleted."

# ─── Database Migration ───
dev-migrate: ## Run Alembic migrations (waits for Postgres)
	@echo "Waiting for Postgres to be ready..."
	@for i in 1 2 3 4 5 6 7 8 9 10; do \
		$(COMPOSE_DEV) exec -T postgres pg_isready -U blackbox > /dev/null 2>&1 && break; \
		echo "  Postgres not ready, retrying ($$i/10)..."; \
		sleep 2; \
	done
	cd backend && $(CURDIR)/$(VENV_PY) -m alembic upgrade head
	@echo "Migrations complete."

# ─── Application Servers ───
dev-backend: ## Start backend with hot-reload
	cd backend && $(CURDIR)/$(VENV_PY) -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

dev-frontend: ## Start frontend with hot-reload
	cd frontend && npm run dev

# ─── Full Stack ───
dev: dev-infra ## Start full dev stack
	@echo "Waiting for infra to be healthy..."
	@for i in 1 2 3 4 5 6 7 8 9 10; do \
		$(COMPOSE_DEV) exec -T postgres pg_isready -U blackbox > /dev/null 2>&1 && break; \
		echo "  Waiting for Postgres ($$i/10)..."; \
		sleep 2; \
	done
	@echo "Running migrations..."
	@cd backend && $(CURDIR)/$(VENV_PY) -m alembic upgrade head
	@echo "Starting backend and frontend..."
	@echo "  Backend:  http://localhost:8000"
	@echo "  Frontend: http://localhost:3000"
	@echo ""
	@echo "Press Ctrl+C to stop. Starting backend first, then frontend..."
	$(MAKE) dev-backend &
	$(MAKE) dev-frontend
```

**验证**: `make help` 显示所有 targets 和说明。

---

### Task 7: 验证

执行以下检查:

1. `docker compose -f docker-compose.dev.yml config` → 无错误
2. `.gitignore` 中 `.env.dev` 不被忽略
3. `frontend/next.config.ts` 保留 `output: "standalone"` 且含 `rewrites`
4. `.env.dev` 的 `DATABASE_URL` 含 `@localhost:`
5. `docker-compose.yml` 未被修改（`git diff docker-compose.yml` 无输出）
