ARG RUST_BUILDER_IMAGE=rust:1.90-slim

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

# ───── Stage 3: Backend dependencies ─────
FROM python:3.12-slim AS backend-builder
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

# ───── Stage 5: Shared runtime base ─────
FROM python:3.12-slim AS runtime-base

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

# ───── Stage 6: Independently versionable runtime units ─────
FROM runtime-base AS api-runtime
LABEL io.blackbox.runtime-unit="api"
ENV BLACKBOX_RUNTIME_ROLE=api

FROM runtime-base AS worker-runtime
LABEL io.blackbox.runtime-unit="worker"
ENV BLACKBOX_RUNTIME_ROLE=worker

FROM runtime-base AS scheduler-runtime
LABEL io.blackbox.runtime-unit="scheduler"
ENV BLACKBOX_RUNTIME_ROLE=scheduler

FROM runtime-base AS frontend-runtime
LABEL io.blackbox.runtime-unit="frontend"
ENV BLACKBOX_RUNTIME_ROLE=frontend

FROM runtime-base AS gateway-runtime
LABEL io.blackbox.runtime-unit="gateway"
ENV BLACKBOX_RUNTIME_ROLE=gateway

FROM runtime-base AS rust-api-runtime
LABEL io.blackbox.runtime-unit="rust-api"
ENV BLACKBOX_RUNTIME_ROLE=rust-api

FROM runtime-base AS rust-memory-writeback-worker-runtime
LABEL io.blackbox.runtime-unit="rust-memory-writeback-worker"
ENV BLACKBOX_RUNTIME_ROLE=rust-memory-writeback-worker

FROM runtime-base AS rust-memory-rebuild-worker-runtime
LABEL io.blackbox.runtime-unit="rust-memory-rebuild-worker"
ENV BLACKBOX_RUNTIME_ROLE=rust-memory-rebuild-worker

FROM runtime-base AS rust-export-worker-runtime
LABEL io.blackbox.runtime-unit="rust-export-worker"
ENV BLACKBOX_RUNTIME_ROLE=rust-export-worker

FROM runtime-base AS rust-backup-worker-runtime
LABEL io.blackbox.runtime-unit="rust-backup-worker"
ENV BLACKBOX_RUNTIME_ROLE=rust-backup-worker

FROM runtime-base AS rust-backup-cron-scheduler-once-runtime
LABEL io.blackbox.runtime-unit="rust-backup-cron-scheduler-once"
ENV BLACKBOX_RUNTIME_ROLE=rust-backup-cron-scheduler-once

FROM runtime-base AS rust-restore-worker-runtime
LABEL io.blackbox.runtime-unit="rust-restore-worker"
ENV BLACKBOX_RUNTIME_ROLE=rust-restore-worker

FROM runtime-base AS rust-maintenance-worker-runtime
LABEL io.blackbox.runtime-unit="rust-maintenance-worker"
ENV BLACKBOX_RUNTIME_ROLE=rust-maintenance-worker

FROM runtime-base AS all-in-one-runtime
LABEL io.blackbox.runtime-unit="all"
ENV BLACKBOX_RUNTIME_ROLE=all
