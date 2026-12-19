.PHONY: help dev dev-setup dev-infra dev-infra-down dev-infra-reset migrate dev-migrate bootstrap-admin dev-api dev-worker dev-scheduler test test-backend test-frontend test-e2e fmt clippy ios-generate check-ios-contract test-ios test-ios-prod archive-ios package-ios-ipa ios-archive-gate evolve-status evolve-invariants evolve-eval evolve-test evolve-report

COMPOSE_DEV := docker compose -f docker-compose.dev.yml
BLACKBOX_ENV_FILE ?= .env
RUST_MANIFEST := rust/Cargo.toml
IOS_SCHEME_DEV := BlackBox-Dev
IOS_SCHEME_PROD := BlackBox-Prod
IOS_PHONE_DESTINATION ?= platform=iOS Simulator,name=iPhone 17,OS=latest
IOS_TABLET_DESTINATION ?= platform=iOS Simulator,name=iPad Pro 13-inch (M5),OS=latest
IOS_ARCHIVE_PATH ?= build/ios/BlackBox.xcarchive
IOS_IPA_PATH ?= build/ios/BlackBox.ipa
# 发布流程用 tag 推导的版本覆盖这两个值;留空则由 ios/project.yml 提供。
IOS_EXPECTED_MARKETING_VERSION ?=
IOS_EXPECTED_BUILD_VERSION ?=

help: ## Show this help
	@echo ""
	@echo "BlackBox Rust Development Commands"
	@echo "=================================="
	@echo ""
	@echo "  make dev-setup       Fetch Rust dependencies and create local env files"
	@echo "  make dev             Start infra, migrate, then run API/workers/scheduler"
	@echo "  make dev-infra       Start PostgreSQL, Redis and Hindsight"
	@echo "  make dev-infra-down  Stop development infrastructure"
	@echo "  make dev-infra-reset Stop infrastructure and delete development data volumes"
	@echo "  make migrate         Run SQLx migrations from BLACKBOX_ENV_FILE"
	@echo "  make bootstrap-admin Create or update the initial administrator"
	@echo "  make test-backend    Run the Rust workspace test suite"
	@echo "  make test-frontend   Run frontend unit tests"
	@echo "  make test-e2e        Run Playwright E2E tests"
	@echo "  make test-ios        Run deterministic Networking and app tests"
	@echo "  make test-ios-prod   Run Prod-config app unit tests (iPhone + iPad)"
	@echo "  make archive-ios     Produce and validate an unsigned Prod archive"
	@echo "  make package-ios-ipa Package that archive into an unsigned IPA + checksum"
	@echo "  make ios-archive-gate IOS_API_BASE_URL=https://host"
	@echo ""
	@echo "Prerequisites: Rust 1.90+, Docker Desktop, GNU Make; Xcode 26.6+ and XcodeGen 2.46.0 for iOS"

dev-setup: ## First-time project setup
	cargo fetch --manifest-path $(RUST_MANIFEST)
	@if [ ! -f .env.dev ] && [ -f .env.dev.example ]; then cp .env.dev.example .env.dev; fi
	@if [ ! -f .env ] && [ -f .env.example ]; then cp .env.example .env; fi
	@mkdir -p storage

dev-infra: ## Start PostgreSQL, Redis and Hindsight
	$(COMPOSE_DEV) up -d

dev-infra-down: ## Stop development infrastructure
	$(COMPOSE_DEV) down

dev-infra-reset: ## Stop development infrastructure and delete volumes
	$(COMPOSE_DEV) down -v

migrate: ## Run SQLx migrations using BLACKBOX_ENV_FILE
	@test -f "$(BLACKBOX_ENV_FILE)" || (echo "Missing env file: $(BLACKBOX_ENV_FILE)" >&2; exit 1)
	@set -a; . ./$(BLACKBOX_ENV_FILE); set +a; \
		cargo run --manifest-path $(RUST_MANIFEST) -p blackbox-migrate

dev-migrate: ## Wait for development PostgreSQL and run SQLx migrations
	@for i in 1 2 3 4 5 6 7 8 9 10; do \
		$(COMPOSE_DEV) exec -T postgres pg_isready -U blackbox >/dev/null 2>&1 && break; \
		echo "PostgreSQL not ready ($$i/10)"; sleep 2; \
	done
	$(MAKE) migrate BLACKBOX_ENV_FILE=.env.dev

bootstrap-admin: ## Create or update the initial administrator
	@test -f "$(BLACKBOX_ENV_FILE)" || (echo "Missing env file: $(BLACKBOX_ENV_FILE)" >&2; exit 1)
	@set -a; . ./$(BLACKBOX_ENV_FILE); set +a; \
		cargo run --manifest-path $(RUST_MANIFEST) -p blackbox-api-shell --bin blackbox-bootstrap-admin

dev-api: ## Start the Rust API
	@set -a; . ./.env.dev; set +a; \
		STORAGE_PATH="$$(cd storage && pwd)" \
		RUST_API_BIND_ADDR="127.0.0.1:$${RUST_API_PORT:-8080}" \
		cargo run --manifest-path $(RUST_MANIFEST) -p blackbox-api-shell --bin blackbox-api

dev-worker: ## Start all Rust job workers
	@set -a; . ./.env.dev; set +a; \
		STORAGE_PATH="$$(cd storage && pwd)" \
		BLACKBOX_WORKER_KIND=all \
		cargo run --manifest-path $(RUST_MANIFEST) -p blackbox-api-shell --bin blackbox-worker

dev-scheduler: ## Start all Rust periodic schedulers
	@set -a; . ./.env.dev; set +a; \
		STORAGE_PATH="$$(cd storage && pwd)" \
		BLACKBOX_SCHEDULER_KIND=all \
		cargo run --manifest-path $(RUST_MANIFEST) -p blackbox-api-shell --bin blackbox-scheduler

dev: dev-infra dev-migrate ## Start the Rust backend stack
	@trap 'kill 0' INT TERM; \
		$(MAKE) dev-api & \
		$(MAKE) dev-worker & \
		$(MAKE) dev-scheduler & \
		wait

fmt: ## Check Rust formatting
	cd rust && cargo fmt --all --check

clippy: ## Run strict Rust lints
	cd rust && cargo clippy --workspace --all-targets --all-features -- -D warnings

test-backend: ## Run all Rust backend tests
	cd rust && cargo test --workspace

test-frontend: ## Run frontend unit tests
	cd frontend && npm test

test-e2e: ## Run Playwright E2E tests
	cd e2e && npx playwright test

test: test-backend test-frontend ## Run backend and frontend unit tests

ios-generate: ## Generate the iOS Xcode project
	cd ios && xcodegen generate

check-ios-contract: ## Verify generated and vendored iOS OpenAPI contracts
	./scripts/check-ios-contract.sh

test-ios: ios-generate ## Run deterministic iOS package and app tests
	cd ios/Packages/Networking && swift test --skip 'IntegrationTests'
	cd ios && xcodebuild -project BlackBox.xcodeproj -scheme $(IOS_SCHEME_DEV) \
		-skipPackagePluginValidation \
		-destination '$(IOS_PHONE_DESTINATION)' \
		-destination '$(IOS_TABLET_DESTINATION)' test

test-ios-prod: ios-generate ## Run Prod-config app unit tests (iPhone + iPad)
	# Prod 归档必须关闭 testability;ENABLE_TESTABILITY=YES 只作为本调用命令行覆盖,
	# 不写入 ios/project.yml 的 Prod 配置,因此 archive-ios 产物不受影响。
	cd ios && xcodebuild -project BlackBox.xcodeproj -scheme $(IOS_SCHEME_PROD) \
		-skipPackagePluginValidation \
		-destination '$(IOS_PHONE_DESTINATION)' \
		-destination '$(IOS_TABLET_DESTINATION)' \
		ENABLE_TESTABILITY=YES \
		-only-testing:BlackBoxTests \
		test

archive-ios: ios-generate ## Produce and validate an unsigned Prod archive
	IOS_API_BASE_URL='$(IOS_API_BASE_URL)' IOS_ARCHIVE_PATH='$(IOS_ARCHIVE_PATH)' \
	IOS_EXPECTED_MARKETING_VERSION='$(IOS_EXPECTED_MARKETING_VERSION)' \
	IOS_EXPECTED_BUILD_VERSION='$(IOS_EXPECTED_BUILD_VERSION)' \
		./scripts/archive-ios.sh

package-ios-ipa: ## Package the unsigned archive into an unsigned IPA + sha256
	IOS_ARCHIVE_PATH='$(IOS_ARCHIVE_PATH)' IOS_IPA_PATH='$(IOS_IPA_PATH)' \
	IOS_API_BASE_URL='$(IOS_API_BASE_URL)' \
	IOS_EXPECTED_MARKETING_VERSION='$(IOS_EXPECTED_MARKETING_VERSION)' \
	IOS_EXPECTED_BUILD_VERSION='$(IOS_EXPECTED_BUILD_VERSION)' \
		./scripts/package-ios-ipa.sh

ios-archive-gate: check-ios-contract test-ios archive-ios ## Run the complete unsigned iOS archive gate

evolve-status: ## Show BlackBox EvoLoop status and next priority target
	python3 scripts/evolution/evolve.py status

evolve-invariants: ## Run deterministic mechanical invariants scanner
	python3 scripts/evolution/invariants.py

evolve-eval: ## Run immutable fitness evaluation (standard profile)
	python3 scripts/evolution/evaluate_fitness.py --profile standard

evolve-test: ## Run EvoLoop harness and anti-gaming end-to-end tests
	python3 -m unittest discover -s tests/evolution -v

evolve-report: ## Render evolution/REPORT.md and evolution/dashboard.html
	python3 scripts/evolution/evolve.py render-report
