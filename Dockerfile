ARG RUST_BUILDER_IMAGE=rust:1.90-slim
ARG RUST_RUNTIME_BASE_IMAGE=debian:bookworm-slim

# ───── Stage 1: Frontend dependencies ─────
FROM node:20-alpine AS frontend-deps
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

# ───── Stage 2: Frontend build ─────
FROM node:20-alpine AS frontend-builder
WORKDIR /app
COPY --from=frontend-deps /app/node_modules ./node_modules
COPY frontend/ .
ENV NEXT_PUBLIC_API_URL=
RUN npm run build

# ───── Stage 3: Python rollback backend dependencies ─────
FROM python:3.12-slim AS backend-builder
LABEL io.blackbox.runtime-profile="python-rollback"
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential libpq-dev \
    && rm -rf /var/lib/apt/lists/*
COPY backend/requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# ───── Stage 4: Rust API build ─────
FROM ${RUST_BUILDER_IMAGE} AS rust-builder
WORKDIR /app/rust
COPY rust/Cargo.toml rust/Cargo.lock ./
COPY rust/crates ./crates
RUN mkdir -p /app/backend/app/services
COPY backend/app/services/prompt_template_defaults.json /app/backend/app/services/prompt_template_defaults.json
COPY backend/app/services/table_fill_default_scheme.json /app/backend/app/services/table_fill_default_scheme.json
COPY backend/app/services/table_scheme_default.json /app/backend/app/services/table_scheme_default.json
RUN cargo build --release -p blackbox-api-shell

# ───── Stage 5: Python rollback runtime base ─────
FROM python:3.12-slim AS runtime-base
LABEL io.blackbox.runtime-profile="python-rollback"

ARG NODE_MAJOR=20

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 libmagic1 ca-certificates curl gettext-base gnupg nginx \
    && mkdir -p /etc/apt/keyrings \
    && curl -fsSL https://deb.nodesource.com/gpgkey/nodesource-repo.gpg.key \
       | gpg --dearmor -o /etc/apt/keyrings/nodesource.gpg \
    && echo "deb [signed-by=/etc/apt/keyrings/nodesource.gpg] https://deb.nodesource.com/node_${NODE_MAJOR}.x nodistro main" \
       > /etc/apt/sources.list.d/nodesource.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends nodejs \
    && apt-get purge -y curl gnupg \
    && apt-get autoremove -y \
    && rm -rf /var/lib/apt/lists/*

# Backend
COPY --from=backend-builder /install /usr/local
WORKDIR /app/backend
COPY backend/ .
ENV PYTHONPATH=/app/backend

# Frontend (Next.js standalone output)
WORKDIR /app/frontend
COPY --from=frontend-builder /app/public ./public
COPY --from=frontend-builder /app/.next/standalone ./
COPY --from=frontend-builder /app/.next/static ./.next/static

# Rust API binary
COPY --from=rust-builder /app/rust/target/release/blackbox-api-shell /usr/local/bin/blackbox-rust-api

# Nginx config template
WORKDIR /app
COPY nginx.conf /app/nginx.conf.template

# Entrypoint
COPY docker-entrypoint.sh .
RUN chmod +x docker-entrypoint.sh

EXPOSE 3000 8000 8080

CMD ["./docker-entrypoint.sh"]

# ───── Stage 6: Web runtime base without Python backend/runtime ─────
FROM node:20-bookworm-slim AS web-runtime-base

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl gettext-base nginx \
    && rm -rf /var/lib/apt/lists/*

# Frontend (Next.js standalone output)
WORKDIR /app/frontend
COPY --from=frontend-builder /app/public ./public
COPY --from=frontend-builder /app/.next/standalone ./
COPY --from=frontend-builder /app/.next/static ./.next/static

# Nginx config template
WORKDIR /app
COPY nginx.conf /app/nginx.conf.template

# Entrypoint
COPY docker-entrypoint-web.sh .
RUN chmod +x docker-entrypoint-web.sh

EXPOSE 3000 3001

CMD ["./docker-entrypoint-web.sh"]

# ───── Stage 7: Rust runtime base without Python backend/runtime ─────
FROM ${RUST_RUNTIME_BASE_IMAGE} AS rust-runtime-base

RUN apt-get update && apt-get install -y --no-install-recommends \
    bash ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY --from=rust-builder /app/rust/target/release/blackbox-api-shell /usr/local/bin/blackbox-rust-api
COPY docker-entrypoint-rust.sh .
RUN chmod +x docker-entrypoint-rust.sh

EXPOSE 8080

CMD ["./docker-entrypoint-rust.sh"]

# ───── Stage 8: Independently versionable runtime units ─────
FROM runtime-base AS api-runtime
LABEL io.blackbox.runtime-unit="api"
LABEL io.blackbox.runtime-profile="python-rollback"
ENV BLACKBOX_RUNTIME_ROLE=api

FROM runtime-base AS worker-runtime
LABEL io.blackbox.runtime-unit="worker"
LABEL io.blackbox.runtime-profile="python-rollback"
ENV BLACKBOX_RUNTIME_ROLE=worker

FROM runtime-base AS scheduler-runtime
LABEL io.blackbox.runtime-unit="scheduler"
LABEL io.blackbox.runtime-profile="python-rollback"
ENV BLACKBOX_RUNTIME_ROLE=scheduler

FROM web-runtime-base AS frontend-runtime
LABEL io.blackbox.runtime-unit="frontend"
ENV BLACKBOX_RUNTIME_ROLE=frontend

FROM web-runtime-base AS gateway-runtime
LABEL io.blackbox.runtime-unit="gateway"
ENV BLACKBOX_RUNTIME_ROLE=gateway

FROM rust-runtime-base AS rust-api-runtime
LABEL io.blackbox.runtime-unit="rust-api"
ENV BLACKBOX_RUNTIME_ROLE=rust-api

FROM rust-runtime-base AS rust-memory-writeback-worker-runtime
LABEL io.blackbox.runtime-unit="rust-memory-writeback-worker"
ENV BLACKBOX_RUNTIME_ROLE=rust-memory-writeback-worker

FROM rust-runtime-base AS rust-memory-rebuild-worker-runtime
LABEL io.blackbox.runtime-unit="rust-memory-rebuild-worker"
ENV BLACKBOX_RUNTIME_ROLE=rust-memory-rebuild-worker

FROM rust-runtime-base AS rust-export-worker-runtime
LABEL io.blackbox.runtime-unit="rust-export-worker"
ENV BLACKBOX_RUNTIME_ROLE=rust-export-worker

FROM rust-runtime-base AS rust-backup-worker-runtime
LABEL io.blackbox.runtime-unit="rust-backup-worker"
ENV BLACKBOX_RUNTIME_ROLE=rust-backup-worker

FROM rust-runtime-base AS rust-backup-cron-scheduler-once-runtime
LABEL io.blackbox.runtime-unit="rust-backup-cron-scheduler-once"
ENV BLACKBOX_RUNTIME_ROLE=rust-backup-cron-scheduler-once

FROM rust-runtime-base AS rust-backup-cron-scheduler-runtime
LABEL io.blackbox.runtime-unit="rust-backup-cron-scheduler"
ENV BLACKBOX_RUNTIME_ROLE=rust-backup-cron-scheduler

FROM rust-runtime-base AS rust-moments-diary-cron-scheduler-preview-runtime
LABEL io.blackbox.runtime-unit="rust-moments-diary-cron-scheduler-preview"
ENV BLACKBOX_RUNTIME_ROLE=rust-moments-diary-cron-scheduler-preview

FROM rust-runtime-base AS rust-moments-diary-cron-scheduler-enqueue-once-runtime
LABEL io.blackbox.runtime-unit="rust-moments-diary-cron-scheduler-enqueue-once"
ENV BLACKBOX_RUNTIME_ROLE=rust-moments-diary-cron-scheduler-enqueue-once

FROM rust-runtime-base AS rust-moments-diary-cron-scheduler-duplicate-probe-runtime
LABEL io.blackbox.runtime-unit="rust-moments-diary-cron-scheduler-duplicate-probe"
ENV BLACKBOX_RUNTIME_ROLE=rust-moments-diary-cron-scheduler-duplicate-probe

FROM rust-runtime-base AS rust-moments-diary-cron-scheduler-runtime
LABEL io.blackbox.runtime-unit="rust-moments-diary-cron-scheduler"
ENV BLACKBOX_RUNTIME_ROLE=rust-moments-diary-cron-scheduler

FROM rust-runtime-base AS rust-moments-diary-worker-claim-once-runtime
LABEL io.blackbox.runtime-unit="rust-moments-diary-worker-claim-once"
ENV BLACKBOX_RUNTIME_ROLE=rust-moments-diary-worker-claim-once

FROM rust-runtime-base AS rust-moments-diary-worker-dispose-once-runtime
LABEL io.blackbox.runtime-unit="rust-moments-diary-worker-dispose-once"
ENV BLACKBOX_RUNTIME_ROLE=rust-moments-diary-worker-dispose-once

FROM rust-runtime-base AS rust-moments-diary-worker-runtime
LABEL io.blackbox.runtime-unit="rust-moments-diary-worker"
ENV BLACKBOX_RUNTIME_ROLE=rust-moments-diary-worker

FROM rust-runtime-base AS rust-restore-worker-runtime
LABEL io.blackbox.runtime-unit="rust-restore-worker"
ENV BLACKBOX_RUNTIME_ROLE=rust-restore-worker

FROM rust-runtime-base AS rust-maintenance-worker-runtime
LABEL io.blackbox.runtime-unit="rust-maintenance-worker"
ENV BLACKBOX_RUNTIME_ROLE=rust-maintenance-worker
ENV BLACKBOX_RUST_ROLE=maintenance-worker

FROM runtime-base AS all-in-one-runtime
LABEL io.blackbox.runtime-unit="all"
LABEL io.blackbox.runtime-profile="python-rollback"
ENV BLACKBOX_RUNTIME_ROLE=all
