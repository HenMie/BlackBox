.PHONY: help dev dev-infra dev-infra-down dev-infra-reset dev-backend dev-rust-api dev-rust-memory-writeback-worker dev-rust-memory-rebuild-worker dev-rust-export-worker dev-rust-backup-worker dev-rust-restore-worker dev-rust-backup-cron-scheduler dev-rust-moments-diary-cron-scheduler-preview dev-rust-moments-diary-cron-scheduler-enqueue-once dev-rust-moments-diary-cron-scheduler-duplicate-probe dev-rust-moments-diary-cron-scheduler dev-rust-moments-diary-worker-claim-once dev-rust-moments-diary-worker-dispose-once dev-rust-moments-diary-worker dev-rust-maintenance-worker dev-frontend dev-worker dev-scheduler dev-setup dev-migrate test test-backend test-frontend test-e2e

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
	@echo "  make dev-setup       First-time setup (venv, deps, env files)"
	@echo "  make dev             Start full Rust dev stack (infra + Rust API/workers + frontend)"
	@echo "  make dev-infra       Start Docker infra (Postgres + Redis)"
	@echo "  make dev-infra-down  Stop Docker infra"
	@echo "  make dev-infra-reset Stop Docker infra and delete data volumes"
	@echo "  make dev-backend     Start Python rollback API with hot-reload"
	@echo "  make dev-rust-api    Start Rust API lane"
	@echo "  make dev-rust-backup-worker Start Rust backup artifact worker"
	@echo "  make dev-rust-backup-cron-scheduler Start persistent Rust backup cron scheduler (gated)"
	@echo "  make dev-rust-moments-diary-cron-scheduler-preview Start Rust moments/diary cron scheduler preview once"
	@echo "  make dev-rust-moments-diary-cron-scheduler-enqueue-once Start Rust moments/diary cron scheduler enqueue once"
	@echo "  make dev-rust-moments-diary-cron-scheduler-duplicate-probe Start Rust moments/diary cron scheduler duplicate probe once"
	@echo "  make dev-rust-moments-diary-cron-scheduler Start persistent Rust moments/diary cron scheduler (gated)"
	@echo "  make dev-rust-moments-diary-worker-claim-once Run Rust moments/diary worker claim drill once"
	@echo "  make dev-rust-moments-diary-worker-dispose-once Run Rust moments/diary worker dispose drill once"
	@echo "  make dev-rust-moments-diary-worker Start persistent Rust moments/diary worker execution foundation (gated)"
	@echo "  make dev-rust-maintenance-worker Start Rust maintenance error-log cleanup worker"
	@echo "  make dev-frontend    Start frontend with hot-reload"
	@echo "  make dev-worker      Start Python rollback TaskIQ worker"
	@echo "  make dev-scheduler   Start Python rollback TaskIQ scheduler"
	@echo "  make dev-migrate     Run database migrations"
	@echo ""
	@echo "Testing:"
	@echo "  make test            Run all tests (backend + frontend)"
	@echo "  make test-backend    Run backend pytest suite"
	@echo "  make test-frontend   Run frontend vitest suite"
	@echo "  make test-e2e        Run Playwright E2E tests"
	@echo ""
	@echo "Prerequisites:"
	@echo "  - Python 3.12+     migration tooling / explicit rollback profile only"
	@echo "  - Node.js 20+      https://nodejs.org/"
	@echo "  - Docker Desktop    https://www.docker.com/products/docker-desktop"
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
	@if [ ! -f .env.dev ] && [ -f .env.dev.example ]; then cp .env.dev.example .env.dev && echo "  Copied .env.dev.example -> .env.dev"; else echo "  .env.dev already exists or no template, skipping"; fi
	@if [ ! -f backend/.env ]; then cp .env.dev backend/.env && echo "  Copied .env.dev -> backend/.env"; else echo "  backend/.env already exists, skipping"; fi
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
	@cp .env.dev backend/.env && echo "Synced .env.dev -> backend/.env"
	cd backend && $(CURDIR)/$(VENV_PY) -m alembic upgrade head
	@echo "Migrations complete."

# ─── Application Servers ───
dev-backend: ## Start Python rollback API with hot-reload
	@cp .env.dev backend/.env && echo "Synced .env.dev -> backend/.env"
	cd backend && $(CURDIR)/$(VENV_PY) -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

dev-rust-api: ## Start Rust API lane
	@set -a; \
	. ./.env.dev; \
	set +a; \
	RUST_API_BIND_ADDR="127.0.0.1:$${RUST_API_PORT:-8080}" \
	cargo run --manifest-path rust/Cargo.toml -p blackbox-api-shell --bin blackbox-api-shell

dev-rust-memory-writeback-worker: ## Start Rust memory writeback worker
	@set -a; \
	. ./.env.dev; \
	set +a; \
	BLACKBOX_RUST_ROLE="memory-writeback-worker" \
	cargo run --manifest-path rust/Cargo.toml -p blackbox-api-shell --bin blackbox-api-shell

dev-rust-memory-rebuild-worker: ## Start Rust memory rebuild worker
	@set -a; \
	. ./.env.dev; \
	set +a; \
	BLACKBOX_RUST_ROLE="memory-rebuild-worker" \
	cargo run --manifest-path rust/Cargo.toml -p blackbox-api-shell --bin blackbox-api-shell

dev-rust-export-worker: ## Start Rust export worker
	@set -a; \
	. ./.env.dev; \
	set +a; \
	BLACKBOX_RUST_ROLE="export-worker" \
	cargo run --manifest-path rust/Cargo.toml -p blackbox-api-shell --bin blackbox-api-shell

dev-rust-backup-worker: ## Start Rust backup worker
	@set -a; \
	. ./.env.dev; \
	set +a; \
	BLACKBOX_RUST_ROLE="backup-worker" \
	cargo run --manifest-path rust/Cargo.toml -p blackbox-api-shell --bin blackbox-api-shell

dev-rust-restore-worker: ## Start Rust restore worker
	@set -a; \
	. ./.env.dev; \
	set +a; \
	BLACKBOX_RUST_ROLE="restore-worker" \
	cargo run --manifest-path rust/Cargo.toml -p blackbox-api-shell --bin blackbox-api-shell

dev-rust-backup-cron-scheduler: ## Run persistent Rust backup cron scheduler behind explicit gates
	@set -a; \
	. ./.env.dev; \
	set +a; \
	BLACKBOX_RUST_ROLE="backup-cron-scheduler" \
	PYTHON_BACKUP_CRON_ENABLED="false" \
	RUST_BACKUP_CRON_SCHEDULER_ENABLED="$${RUST_BACKUP_CRON_SCHEDULER_ENABLED:-true}" \
	RUST_BACKUP_CRON_SCHEDULER_INTERVAL_MS="$${RUST_BACKUP_CRON_SCHEDULER_INTERVAL_MS:-60000}" \
	RUST_BACKUP_CRON_SCHEDULER_MAX_ITERATIONS="$${RUST_BACKUP_CRON_SCHEDULER_MAX_ITERATIONS:-1}" \
	cargo run --manifest-path rust/Cargo.toml -p blackbox-api-shell --bin blackbox-api-shell

dev-rust-moments-diary-cron-scheduler-preview: ## Run Rust moments/diary cron scheduler preview once
	@set -a; \
	. ./.env.dev; \
	set +a; \
	BLACKBOX_RUST_ROLE="moments-diary-cron-scheduler-preview" \
	PYTHON_MOMENTS_CRON_ENABLED="false" \
	PYTHON_DIARY_CRON_ENABLED="false" \
	cargo run --manifest-path rust/Cargo.toml -p blackbox-api-shell --bin blackbox-api-shell

dev-rust-moments-diary-cron-scheduler-enqueue-once: ## Run Rust moments/diary cron scheduler enqueue once
	@set -a; \
	. ./.env.dev; \
	set +a; \
	BLACKBOX_RUST_ROLE="moments-diary-cron-scheduler-enqueue-once" \
	PYTHON_MOMENTS_CRON_ENABLED="false" \
	PYTHON_DIARY_CRON_ENABLED="false" \
	RUST_MOMENTS_DIARY_CRON_ENQUEUE_ENABLED="true" \
	cargo run --manifest-path rust/Cargo.toml -p blackbox-api-shell --bin blackbox-api-shell

dev-rust-moments-diary-cron-scheduler-duplicate-probe: ## Run Rust moments/diary cron scheduler duplicate probe once
	@set -a; \
	. ./.env.dev; \
	set +a; \
	BLACKBOX_RUST_ROLE="moments-diary-cron-scheduler-duplicate-probe" \
	PYTHON_MOMENTS_CRON_ENABLED="false" \
	PYTHON_DIARY_CRON_ENABLED="false" \
	RUST_MOMENTS_DIARY_CRON_DUPLICATE_PROBE_ENABLED="true" \
	cargo run --manifest-path rust/Cargo.toml -p blackbox-api-shell --bin blackbox-api-shell

dev-rust-moments-diary-cron-scheduler: ## Run persistent Rust moments/diary cron scheduler behind explicit gates
	@set -a; \
	. ./.env.dev; \
	set +a; \
	BLACKBOX_RUST_ROLE="moments-diary-cron-scheduler" \
	PYTHON_MOMENTS_CRON_ENABLED="false" \
	PYTHON_DIARY_CRON_ENABLED="false" \
	RUST_MOMENTS_DIARY_CRON_SCHEDULER_ENABLED="$${RUST_MOMENTS_DIARY_CRON_SCHEDULER_ENABLED:-true}" \
	RUST_MOMENTS_DIARY_CRON_ENQUEUE_ENABLED="$${RUST_MOMENTS_DIARY_CRON_ENQUEUE_ENABLED:-true}" \
	RUST_MOMENTS_DIARY_CRON_SCHEDULER_INTERVAL_MS="$${RUST_MOMENTS_DIARY_CRON_SCHEDULER_INTERVAL_MS:-60000}" \
	RUST_MOMENTS_DIARY_CRON_SCHEDULER_MAX_ITERATIONS="$${RUST_MOMENTS_DIARY_CRON_SCHEDULER_MAX_ITERATIONS:-1}" \
	cargo run --manifest-path rust/Cargo.toml -p blackbox-api-shell --bin blackbox-api-shell

dev-rust-moments-diary-worker-claim-once: ## Run Rust moments/diary worker claim drill once
	@set -a; \
	. ./.env.dev; \
	set +a; \
	BLACKBOX_RUST_ROLE="moments-diary-worker-claim-once" \
	PYTHON_MOMENTS_WORKER_ENABLED="false" \
	PYTHON_DIARY_WORKER_ENABLED="false" \
	RUST_MOMENTS_DIARY_WORKER_CLAIM_ONCE_ENABLED="true" \
	RUST_MOMENTS_DIARY_WORKER_MAX_EXPIRED_REQUEUES="$${RUST_MOMENTS_DIARY_WORKER_MAX_EXPIRED_REQUEUES:-1}" \
	cargo run --manifest-path rust/Cargo.toml -p blackbox-api-shell --bin blackbox-api-shell

dev-rust-moments-diary-worker-dispose-once: ## Run Rust moments/diary worker dispose drill once
	@set -a; \
	. ./.env.dev; \
	set +a; \
	BLACKBOX_RUST_ROLE="moments-diary-worker-dispose-once" \
	PYTHON_MOMENTS_WORKER_ENABLED="false" \
	PYTHON_DIARY_WORKER_ENABLED="false" \
	RUST_MOMENTS_DIARY_WORKER_DISPOSE_ONCE_ENABLED="true" \
	RUST_MOMENTS_DIARY_WORKER_MAX_EXPIRED_REQUEUES="$${RUST_MOMENTS_DIARY_WORKER_MAX_EXPIRED_REQUEUES:-1}" \
	cargo run --manifest-path rust/Cargo.toml -p blackbox-api-shell --bin blackbox-api-shell

dev-rust-moments-diary-worker: ## Run persistent Rust moments/diary worker execution foundation behind explicit gates
	@set -a; \
	. ./.env.dev; \
	set +a; \
	BLACKBOX_RUST_ROLE="moments-diary-worker" \
	PYTHON_MOMENTS_WORKER_ENABLED="false" \
	PYTHON_DIARY_WORKER_ENABLED="false" \
	RUST_MOMENTS_DIARY_WORKER_ENABLED="$${RUST_MOMENTS_DIARY_WORKER_ENABLED:-true}" \
	RUST_MOMENTS_DIARY_WORKER_INTERVAL_MS="$${RUST_MOMENTS_DIARY_WORKER_INTERVAL_MS:-60000}" \
	RUST_MOMENTS_DIARY_WORKER_MAX_ITERATIONS="$${RUST_MOMENTS_DIARY_WORKER_MAX_ITERATIONS:-1}" \
	RUST_MOMENTS_DIARY_WORKER_MAX_EXPIRED_REQUEUES="$${RUST_MOMENTS_DIARY_WORKER_MAX_EXPIRED_REQUEUES:-1}" \
	cargo run --manifest-path rust/Cargo.toml -p blackbox-api-shell --bin blackbox-api-shell

dev-rust-maintenance-worker: ## Start Rust maintenance error-log cleanup worker
	@set -a; \
	. ./.env.dev; \
	set +a; \
	BLACKBOX_RUST_ROLE="maintenance-worker" \
	cargo run --manifest-path rust/Cargo.toml -p blackbox-api-shell --bin blackbox-api-shell

dev-frontend: ## Start frontend with hot-reload against Rust API
	@set -a; \
	. ./.env.dev; \
	set +a; \
	cd frontend && \
	BACKEND_ORIGIN="$${BACKEND_ORIGIN:-http://127.0.0.1:$${RUST_API_PORT:-8080}}" \
	NEXT_PUBLIC_API_URL="$${NEXT_PUBLIC_API_URL:-/api}" \
	npm run dev

dev-worker: ## Start Python rollback TaskIQ worker
	@cp .env.dev backend/.env && echo "Synced .env.dev -> backend/.env"
	cd backend && $(CURDIR)/$(VENV_PY) -m taskiq worker app.taskiq_broker:broker

dev-scheduler: ## Start Python rollback TaskIQ scheduler
	@cp .env.dev backend/.env && echo "Synced .env.dev -> backend/.env"
	cd backend && $(CURDIR)/$(VENV_PY) -m taskiq scheduler app.taskiq_scheduler:scheduler

# ─── Full Stack ───
dev: dev-infra ## Start full Rust dev stack
	@echo "Waiting for infra to be healthy..."
	@for i in 1 2 3 4 5 6 7 8 9 10; do \
		$(COMPOSE_DEV) exec -T postgres pg_isready -U blackbox > /dev/null 2>&1 && break; \
		echo "  Waiting for Postgres ($$i/10)..."; \
		sleep 2; \
	done
	@cp .env.dev backend/.env && echo "Synced .env.dev -> backend/.env"
	@echo "Running migrations (Alembic tooling only; no Python runtime services are started)..."
	@cd backend && $(CURDIR)/$(VENV_PY) -m alembic upgrade head
	@RUST_PORT=$$(awk -F= '/^RUST_API_PORT=/{print $$2}' .env.dev | tail -n 1 | sed 's/[[:space:]]//g'); \
	RUST_PORT=$${RUST_PORT:-8080}; \
	FRONTEND_PORT=$$(awk -F= '/^FRONTEND_PORT=/{print $$2}' .env.dev | tail -n 1 | sed 's/[[:space:]]//g'); \
	FRONTEND_PORT=$${FRONTEND_PORT:-3000}; \
	echo "Starting Rust backend and frontend..."; \
	echo "  Rust API: http://localhost:$$RUST_PORT"; \
	echo "  Frontend: http://localhost:$$FRONTEND_PORT"; \
	echo "  Python runtime: not started by make dev (rollback targets are dev-backend/dev-worker/dev-scheduler)"
	@echo ""
	@echo "Press Ctrl+C to stop Rust dev services."
	@trap 'kill 0' INT TERM; \
		$(MAKE) dev-rust-api & \
		$(MAKE) dev-rust-memory-writeback-worker & \
		$(MAKE) dev-rust-memory-rebuild-worker & \
		$(MAKE) dev-rust-export-worker & \
		$(MAKE) dev-rust-backup-worker & \
		$(MAKE) dev-rust-restore-worker & \
		$(MAKE) dev-rust-maintenance-worker & \
		$(MAKE) dev-frontend & \
		wait

# ─── Testing ───
test-backend: ## Run backend pytest suite
	cd backend && $(CURDIR)/$(VENV_PY) -m pytest

test-frontend: ## Run frontend vitest suite
	cd frontend && npm test

test-e2e: ## Run Playwright E2E tests
	cd e2e && npx playwright test

test: test-backend test-frontend ## Run all unit tests (backend + frontend)
