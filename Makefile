.PHONY: help dev dev-infra dev-infra-down dev-infra-reset dev-backend dev-rust-api dev-rust-memory-writeback-worker dev-rust-export-worker dev-rust-backup-worker dev-frontend dev-worker dev-scheduler dev-setup dev-migrate test test-backend test-frontend test-e2e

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
	@echo "  make dev             Start full dev stack (infra + backend + frontend)"
	@echo "  make dev-infra       Start Docker infra (Postgres + Redis)"
	@echo "  make dev-infra-down  Stop Docker infra"
	@echo "  make dev-infra-reset Stop Docker infra and delete data volumes"
	@echo "  make dev-backend     Start backend with hot-reload"
	@echo "  make dev-rust-api    Start Rust API lane"
	@echo "  make dev-rust-backup-worker Start Rust backup artifact worker"
	@echo "  make dev-frontend    Start frontend with hot-reload"
	@echo "  make dev-worker      Start TaskIQ worker for async tasks"
	@echo "  make dev-scheduler   Start TaskIQ scheduler for cron tasks"
	@echo "  make dev-migrate     Run database migrations"
	@echo ""
	@echo "Testing:"
	@echo "  make test            Run all tests (backend + frontend)"
	@echo "  make test-backend    Run backend pytest suite"
	@echo "  make test-frontend   Run frontend vitest suite"
	@echo "  make test-e2e        Run Playwright E2E tests"
	@echo ""
	@echo "Prerequisites:"
	@echo "  - Python 3.12+     https://www.python.org/downloads/"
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
dev-backend: ## Start backend with hot-reload
	@cp .env.dev backend/.env && echo "Synced .env.dev -> backend/.env"
	cd backend && $(CURDIR)/$(VENV_PY) -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

dev-rust-api: ## Start Rust API lane
	@set -a; \
	. ./.env.dev; \
	set +a; \
	RUST_API_BIND_ADDR="0.0.0.0:$${RUST_API_PORT:-8080}" \
	cargo run --manifest-path rust/Cargo.toml -p blackbox-api-shell

dev-rust-memory-writeback-worker: ## Start Rust memory writeback worker
	@set -a; \
	. ./.env.dev; \
	set +a; \
	BLACKBOX_RUST_ROLE="memory-writeback-worker" \
	cargo run --manifest-path rust/Cargo.toml -p blackbox-api-shell

dev-rust-export-worker: ## Start Rust export worker
	@set -a; \
	. ./.env.dev; \
	set +a; \
	BLACKBOX_RUST_ROLE="export-worker" \
	cargo run --manifest-path rust/Cargo.toml -p blackbox-api-shell

dev-rust-backup-worker: ## Start Rust backup worker
	@set -a; \
	. ./.env.dev; \
	set +a; \
	BLACKBOX_RUST_ROLE="backup-worker" \
	cargo run --manifest-path rust/Cargo.toml -p blackbox-api-shell

dev-frontend: ## Start frontend with hot-reload
	cd frontend && npm run dev

dev-worker: ## Start TaskIQ worker for async tasks
	@cp .env.dev backend/.env && echo "Synced .env.dev -> backend/.env"
	cd backend && $(CURDIR)/$(VENV_PY) -m taskiq worker app.taskiq_broker:broker

dev-scheduler: ## Start TaskIQ scheduler for cron tasks
	@cp .env.dev backend/.env && echo "Synced .env.dev -> backend/.env"
	cd backend && $(CURDIR)/$(VENV_PY) -m taskiq scheduler app.taskiq_scheduler:scheduler

# ─── Full Stack ───
dev: dev-infra ## Start full dev stack
	@echo "Waiting for infra to be healthy..."
	@for i in 1 2 3 4 5 6 7 8 9 10; do \
		$(COMPOSE_DEV) exec -T postgres pg_isready -U blackbox > /dev/null 2>&1 && break; \
		echo "  Waiting for Postgres ($$i/10)..."; \
		sleep 2; \
	done
	@cp .env.dev backend/.env && echo "Synced .env.dev -> backend/.env"
	@echo "Running migrations..."
	@cd backend && $(CURDIR)/$(VENV_PY) -m alembic upgrade head
	@echo "Starting backend and frontend..."
	@echo "  Backend:  http://localhost:8000"
	@echo "  Frontend: http://localhost:3000"
	@RUST_MODE=$$(awk -F= '/^RUST_RUNTIME_MODE=/{print $$2}' .env.dev | tail -n 1); \
	if [ "$$RUST_MODE" = "candidate_write" ]; then \
		echo "  Rust API: http://localhost:$$(awk -F= '/^RUST_API_PORT=/{print $$2}' .env.dev | tail -n 1 | sed 's/[[:space:]]//g' || true)"; \
	fi
	@echo ""
	@echo "Press Ctrl+C to stop both servers."
	@trap 'kill 0' INT TERM; \
		$(MAKE) dev-backend & \
		RUST_MODE=$$(awk -F= '/^RUST_RUNTIME_MODE=/{print $$2}' .env.dev | tail -n 1); \
		if [ "$$RUST_MODE" = "candidate_write" ]; then $(MAKE) dev-rust-api & $(MAKE) dev-rust-memory-writeback-worker & $(MAKE) dev-rust-export-worker & $(MAKE) dev-rust-backup-worker & fi; \
		$(MAKE) dev-worker & \
		$(MAKE) dev-scheduler & \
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
