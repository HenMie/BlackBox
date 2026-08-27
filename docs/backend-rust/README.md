# BlackBox Rust Backend

BlackBox backend production code is Rust-only. The deployable runtime consists
of `blackbox-api`, `blackbox-worker`, `blackbox-scheduler`, and the one-shot
`blackbox-migrate` binary. PostgreSQL, Redis, and Hindsight remain external
services; the server filesystem under `STORAGE_PATH` is the artifact store.

## Runtime boundaries

- `rust/crates/api-shell` owns `/api/v1`, authentication, public contracts,
  media access, backup/import/restore orchestration, and admin routes.
- `blackbox-worker` consumes Redis ready/processing/dead-letter queues with
  lease expiry, retry, and dead-letter semantics.
- `blackbox-scheduler` creates periodic jobs and uses Redis leases to suppress
  duplicate schedules.
- `blackbox-migrate` applies SQLx migrations before API, worker, or scheduler
  startup. API startup never mutates the schema implicitly.
- `rust/crates/provider-gateway` owns provider validation and text/image
  generation. Hindsight is called through the Rust adapter.

## Storage contract

Business code stores logical keys, never absolute paths. Filesystem writes use
temporary files, checksum verification, `fsync`, no-overwrite commit, and
atomic rename. Media access is scoped to the authenticated owner. PostgreSQL
and the filesystem volume are the server-side source of truth; an iOS client
may keep local cache data but must be able to rebuild it from `/api/v1`.

## API contract

Every API error contains `code`, `message`, `request_id`, `retryable`, and an
optional `field_errors` value. Cursor endpoints return stable ordering and
`next_cursor`. Retryable writes accept `Idempotency-Key`; the request hash and
original response are persisted in PostgreSQL. Chat runs use SSE protocol
version 1 with monotonic event IDs, heartbeat events, and explicit `done` or
`error` events.

## Operations

```sh
make dev-setup
make dev-migrate
make dev
make bootstrap-admin ADMIN_EMAIL=... ADMIN_PASSWORD=...
cd rust && cargo fmt --all -- --check
cd rust && cargo clippy --workspace --all-targets --all-features -- -D warnings
cd rust && cargo test --workspace
```

No Python runtime, FastAPI server, TaskIQ worker, or Alembic migration is
required or supported by the backend.
