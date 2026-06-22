#!/bin/bash
set -euo pipefail

ROLE="${BLACKBOX_RUNTIME_ROLE:-rust-api}"

set_rust_common_env() {
  export STORAGE_PATH="${STORAGE_PATH:-/app/backend/storage}"
  export RUST_RUNTIME_MODE="${RUST_RUNTIME_MODE:-candidate_write}"
}

run_rust_api() {
  set_rust_common_env
  export RUST_API_BIND_ADDR="${RUST_API_BIND_ADDR:-0.0.0.0:${RUST_API_PORT:-8080}}"
  exec blackbox-rust-api
}

run_rust_role() {
  local rust_role="$1"
  set_rust_common_env
  export BLACKBOX_RUST_ROLE="$rust_role"
  exec blackbox-rust-api
}

case "$ROLE" in
  rust-api)
    run_rust_api
    ;;
  rust-memory-writeback-worker)
    run_rust_role "memory-writeback-worker"
    ;;
  rust-memory-rebuild-worker)
    run_rust_role "memory-rebuild-worker"
    ;;
  rust-export-worker)
    run_rust_role "export-worker"
    ;;
  rust-backup-worker)
    run_rust_role "backup-worker"
    ;;
  rust-backup-cron-scheduler-once)
    run_rust_role "backup-cron-scheduler-once"
    ;;
  rust-backup-cron-scheduler)
    run_rust_role "backup-cron-scheduler"
    ;;
  rust-moments-diary-cron-scheduler-preview)
    run_rust_role "moments-diary-cron-scheduler-preview"
    ;;
  rust-moments-diary-cron-scheduler-enqueue-once)
    run_rust_role "moments-diary-cron-scheduler-enqueue-once"
    ;;
  rust-moments-diary-cron-scheduler-duplicate-probe)
    run_rust_role "moments-diary-cron-scheduler-duplicate-probe"
    ;;
  rust-moments-diary-cron-scheduler)
    run_rust_role "moments-diary-cron-scheduler"
    ;;
  rust-moments-diary-worker-claim-once)
    run_rust_role "moments-diary-worker-claim-once"
    ;;
  rust-moments-diary-worker-dispose-once)
    run_rust_role "moments-diary-worker-dispose-once"
    ;;
  rust-moments-diary-worker)
    run_rust_role "moments-diary-worker"
    ;;
  rust-restore-worker)
    run_rust_role "restore-worker"
    ;;
  rust-maintenance-worker)
    run_rust_role "maintenance-worker"
    ;;
  *)
    echo "Unknown Rust BLACKBOX_RUNTIME_ROLE: $ROLE" >&2
    exit 1
    ;;
esac
