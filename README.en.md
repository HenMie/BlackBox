# BlackBox

BlackBox production backend is a Rust workspace with `/api/v1` as its client
contract. All end-user functionality is delivered in the native SwiftUI iOS app
(`ios/`), while `frontend/` is strictly the Next.js 16 administrator console
(admin role only; excluded from the core Rust-only `docker-compose.yml` backend
topology). Backend runtime, migrations, queues, and schedules require no Python
or Node.js files.

## Runtime units

- `blackbox-api`: auth, chat, memory, media, social, diary, calendar, stickers,
  backup/restore, and admin APIs.
- `blackbox-worker`: export, backup, restore, maintenance, moments, and diary jobs.
- `blackbox-scheduler`: periodic scheduling with Redis lease deduplication.
- `blackbox-migrate`: one-shot SQLx migration runner, required before other services.
- PostgreSQL, Redis, and Hindsight are external infrastructure; the server
  `STORAGE_PATH` persistent volume stores artifacts.

## Quick start

```sh
cp .env.example .env
make dev-setup
make dev-migrate
make dev
make bootstrap-admin ADMIN_EMAIL=admin@example.com ADMIN_PASSWORD='use-a-real-secret'
```

`make dev` starts PostgreSQL, Redis, Hindsight, the Rust API, worker, and
scheduler. Production uses the Rust-only service topology in
`docker-compose.yml` and does not include a web frontend.

## API contract

Errors contain `code`, `message`, `request_id`, `retryable`, and optional
`field_errors`. List endpoints use stable cursor pagination. Retryable writes
require `Idempotency-Key`; PostgreSQL stores the request hash and original
response. Chat runs use SSE protocol version 1 with monotonic `event_id`,
heartbeat events, and an explicit terminal event.

Media, generated images, backups, exports, imports, and restores use logical
`storage_key` values. Business code does not construct absolute paths. Writes
use temporary files, checksums, `fsync`, no-overwrite commits, and atomic rename;
reads enforce the owning user boundary.

## Verification

```sh
cd rust && cargo fmt --all -- --check
cd rust && cargo clippy --workspace --all-targets --all-features -- -D warnings
cd rust && cargo test --workspace
```
