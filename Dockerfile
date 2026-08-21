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

# ───── Stage 3: Rust API build ─────
FROM ${RUST_BUILDER_IMAGE} AS rust-builder
WORKDIR /app/rust
COPY rust/Cargo.toml rust/Cargo.lock ./
COPY rust/crates ./crates
RUN cargo build --release -p blackbox-api-shell --bins -p blackbox-migrate

# ───── Stage 4: Web runtime ─────
FROM node:20-bookworm-slim AS web-runtime

LABEL io.blackbox.runtime-family="web"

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

# ───── Stage 5: Rust runtime ─────
FROM ${RUST_RUNTIME_BASE_IMAGE} AS rust-runtime

LABEL io.blackbox.runtime-family="rust"

RUN apt-get update && apt-get install -y --no-install-recommends \
    bash ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY --from=rust-builder /app/rust/target/release/blackbox-api /usr/local/bin/blackbox-api
COPY --from=rust-builder /app/rust/target/release/blackbox-worker /usr/local/bin/blackbox-worker
COPY --from=rust-builder /app/rust/target/release/blackbox-scheduler /usr/local/bin/blackbox-scheduler
COPY --from=rust-builder /app/rust/target/release/blackbox-migrate /usr/local/bin/blackbox-migrate
COPY --from=rust-builder /app/rust/target/release/blackbox-bootstrap-admin /usr/local/bin/blackbox-bootstrap-admin
COPY docker-entrypoint-rust.sh .
RUN chmod +x docker-entrypoint-rust.sh

EXPOSE 8080

CMD ["./docker-entrypoint-rust.sh"]
