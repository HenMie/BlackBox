#!/bin/bash
set -euo pipefail

ROLE="${BLACKBOX_RUNTIME_ROLE:-all}"
# Legacy Python launch paths in this file are rollback-profile compatibility
# only. The default production Rust/web runtimes use docker-entrypoint-rust.sh
# and docker-entrypoint-web.sh instead.
PYTHON_ROLLBACK_ENTRYPOINT="${PYTHON_ROLLBACK_ENTRYPOINT:-1}"

run_db_migrations() {
  if [ "${RUN_DB_MIGRATIONS:-0}" = "1" ]; then
    echo "Running database migrations..."
    cd /app/backend
    alembic upgrade head
  fi
}

configure_candidate_write_base_url() {
  if [ -n "${RUST_CANDIDATE_WRITE_BASE_URL:-}" ]; then
    return
  fi

  local rust_host
  if [ "$ROLE" = "all" ]; then
    rust_host="127.0.0.1"
  else
    rust_host="blackbox-rust-api"
  fi

  export RUST_CANDIDATE_WRITE_BASE_URL="http://${rust_host}:${RUST_API_PORT:-8080}"
}

render_nginx_config() {
  local default_api_upstream default_frontend_upstream rust_api_upstream

  if [ "$ROLE" = "all" ]; then
    default_api_upstream="127.0.0.1:${RUST_API_PORT:-8080}"
    default_frontend_upstream="127.0.0.1:${FRONTEND_INTERNAL_PORT:-3001}"
    rust_api_upstream="127.0.0.1:${RUST_API_PORT:-8080}"
  else
    default_api_upstream="blackbox-rust-api:${RUST_API_PORT:-8080}"
    default_frontend_upstream="blackbox-frontend:${FRONTEND_INTERNAL_PORT:-3001}"
    rust_api_upstream="blackbox-rust-api:${RUST_API_PORT:-8080}"
  fi

  export FRONTEND_UPSTREAM="${FRONTEND_UPSTREAM:-$default_frontend_upstream}"
  export DEFAULT_API_UPSTREAM="${DEFAULT_API_UPSTREAM:-$default_api_upstream}"
  export RUST_API_UPSTREAM="${RUST_API_UPSTREAM:-$rust_api_upstream}"
  export CHAT_API_UPSTREAM="${CHAT_API_UPSTREAM:-$RUST_API_UPSTREAM}"
  export TOKEN_USAGE_API_UPSTREAM="${TOKEN_USAGE_API_UPSTREAM:-$RUST_API_UPSTREAM}"
  export MEMORY_WRITEBACK_API_UPSTREAM="${MEMORY_WRITEBACK_API_UPSTREAM:-$RUST_API_UPSTREAM}"
  export BACKUP_READ_API_UPSTREAM="${BACKUP_READ_API_UPSTREAM:-$RUST_API_UPSTREAM}"
  export AUTH_API_UPSTREAM="${AUTH_API_UPSTREAM:-$RUST_API_UPSTREAM}"
  export ERROR_REPORTS_API_UPSTREAM="${ERROR_REPORTS_API_UPSTREAM:-$RUST_API_UPSTREAM}"

  envsubst '
    ${FRONTEND_UPSTREAM}
    ${DEFAULT_API_UPSTREAM}
    ${CHAT_API_UPSTREAM}
    ${TOKEN_USAGE_API_UPSTREAM}
    ${MEMORY_WRITEBACK_API_UPSTREAM}
    ${BACKUP_READ_API_UPSTREAM}
    ${AUTH_API_UPSTREAM}
    ${ERROR_REPORTS_API_UPSTREAM}
    ${RUST_API_UPSTREAM}
  ' < /app/nginx.conf.template > /etc/nginx/nginx.conf
}

run_api() {
  run_db_migrations
  configure_candidate_write_base_url
  cd /app/backend
  exec uvicorn app.main:app \
    --host "${PYTHON_API_HOST:-0.0.0.0}" \
    --port "${PYTHON_API_PORT:-8000}"
}

run_worker() {
  cd /app/backend
  exec taskiq worker app.taskiq_broker:broker
}

run_scheduler() {
  cd /app/backend
  exec taskiq scheduler app.taskiq_scheduler:scheduler
}

run_frontend() {
  cd /app/frontend
  exec env \
    HOSTNAME="${FRONTEND_HOST:-0.0.0.0}" \
    PORT="${FRONTEND_INTERNAL_PORT:-3001}" \
    node server.js
}

run_gateway() {
  render_nginx_config
  exec nginx -g 'daemon off;'
}

run_rust_api() {
  export RUST_API_BIND_ADDR="${RUST_API_BIND_ADDR:-0.0.0.0:${RUST_API_PORT:-8080}}"
  export STORAGE_PATH="${STORAGE_PATH:-/app/backend/storage}"
  export RUST_RUNTIME_MODE="${RUST_RUNTIME_MODE:-candidate_write}"
  exec blackbox-rust-api
}

run_rust_memory_writeback_worker() {
  export BLACKBOX_RUST_ROLE="memory-writeback-worker"
  export STORAGE_PATH="${STORAGE_PATH:-/app/backend/storage}"
  export RUST_RUNTIME_MODE="${RUST_RUNTIME_MODE:-candidate_write}"
  exec blackbox-rust-api
}

run_rust_memory_rebuild_worker() {
  export BLACKBOX_RUST_ROLE="memory-rebuild-worker"
  export STORAGE_PATH="${STORAGE_PATH:-/app/backend/storage}"
  export RUST_RUNTIME_MODE="${RUST_RUNTIME_MODE:-candidate_write}"
  exec blackbox-rust-api
}

run_rust_export_worker() {
  export BLACKBOX_RUST_ROLE="export-worker"
  export STORAGE_PATH="${STORAGE_PATH:-/app/backend/storage}"
  export RUST_RUNTIME_MODE="${RUST_RUNTIME_MODE:-candidate_write}"
  exec blackbox-rust-api
}

run_rust_backup_worker() {
  export BLACKBOX_RUST_ROLE="backup-worker"
  export STORAGE_PATH="${STORAGE_PATH:-/app/backend/storage}"
  export RUST_RUNTIME_MODE="${RUST_RUNTIME_MODE:-candidate_write}"
  exec blackbox-rust-api
}

run_rust_backup_cron_scheduler_once() {
  export BLACKBOX_RUST_ROLE="backup-cron-scheduler-once"
  export PYTHON_BACKUP_CRON_ENABLED="${PYTHON_BACKUP_CRON_ENABLED:-false}"
  export STORAGE_PATH="${STORAGE_PATH:-/app/backend/storage}"
  export RUST_RUNTIME_MODE="${RUST_RUNTIME_MODE:-candidate_write}"
  exec blackbox-rust-api
}

run_rust_backup_cron_scheduler() {
  export BLACKBOX_RUST_ROLE="backup-cron-scheduler"
  export PYTHON_BACKUP_CRON_ENABLED="${PYTHON_BACKUP_CRON_ENABLED:-false}"
  export RUST_BACKUP_CRON_SCHEDULER_ENABLED="${RUST_BACKUP_CRON_SCHEDULER_ENABLED:-true}"
  export RUST_BACKUP_CRON_SCHEDULER_INTERVAL_MS="${RUST_BACKUP_CRON_SCHEDULER_INTERVAL_MS:-60000}"
  export RUST_BACKUP_CRON_SCHEDULER_MAX_ITERATIONS="${RUST_BACKUP_CRON_SCHEDULER_MAX_ITERATIONS:-}"
  export STORAGE_PATH="${STORAGE_PATH:-/app/backend/storage}"
  export RUST_RUNTIME_MODE="${RUST_RUNTIME_MODE:-candidate_write}"
  exec blackbox-rust-api
}

run_rust_moments_diary_cron_scheduler_preview() {
  export BLACKBOX_RUST_ROLE="moments-diary-cron-scheduler-preview"
  export PYTHON_MOMENTS_CRON_ENABLED="${PYTHON_MOMENTS_CRON_ENABLED:-false}"
  export PYTHON_DIARY_CRON_ENABLED="${PYTHON_DIARY_CRON_ENABLED:-false}"
  export STORAGE_PATH="${STORAGE_PATH:-/app/backend/storage}"
  export RUST_RUNTIME_MODE="${RUST_RUNTIME_MODE:-candidate_write}"
  exec blackbox-rust-api
}

run_rust_moments_diary_cron_scheduler_enqueue_once() {
  export BLACKBOX_RUST_ROLE="moments-diary-cron-scheduler-enqueue-once"
  export PYTHON_MOMENTS_CRON_ENABLED="${PYTHON_MOMENTS_CRON_ENABLED:-false}"
  export PYTHON_DIARY_CRON_ENABLED="${PYTHON_DIARY_CRON_ENABLED:-false}"
  export RUST_MOMENTS_DIARY_CRON_ENQUEUE_ENABLED="${RUST_MOMENTS_DIARY_CRON_ENQUEUE_ENABLED:-true}"
  export STORAGE_PATH="${STORAGE_PATH:-/app/backend/storage}"
  export RUST_RUNTIME_MODE="${RUST_RUNTIME_MODE:-candidate_write}"
  exec blackbox-rust-api
}

run_rust_moments_diary_cron_scheduler_duplicate_probe() {
  export BLACKBOX_RUST_ROLE="moments-diary-cron-scheduler-duplicate-probe"
  export PYTHON_MOMENTS_CRON_ENABLED="${PYTHON_MOMENTS_CRON_ENABLED:-false}"
  export PYTHON_DIARY_CRON_ENABLED="${PYTHON_DIARY_CRON_ENABLED:-false}"
  export RUST_MOMENTS_DIARY_CRON_DUPLICATE_PROBE_ENABLED="${RUST_MOMENTS_DIARY_CRON_DUPLICATE_PROBE_ENABLED:-true}"
  export STORAGE_PATH="${STORAGE_PATH:-/app/backend/storage}"
  export RUST_RUNTIME_MODE="${RUST_RUNTIME_MODE:-candidate_write}"
  exec blackbox-rust-api
}

run_rust_moments_diary_cron_scheduler() {
  export BLACKBOX_RUST_ROLE="moments-diary-cron-scheduler"
  export PYTHON_MOMENTS_CRON_ENABLED="${PYTHON_MOMENTS_CRON_ENABLED:-false}"
  export PYTHON_DIARY_CRON_ENABLED="${PYTHON_DIARY_CRON_ENABLED:-false}"
  export RUST_MOMENTS_DIARY_CRON_SCHEDULER_ENABLED="${RUST_MOMENTS_DIARY_CRON_SCHEDULER_ENABLED:-true}"
  export RUST_MOMENTS_DIARY_CRON_ENQUEUE_ENABLED="${RUST_MOMENTS_DIARY_CRON_ENQUEUE_ENABLED:-true}"
  export RUST_MOMENTS_DIARY_CRON_SCHEDULER_INTERVAL_MS="${RUST_MOMENTS_DIARY_CRON_SCHEDULER_INTERVAL_MS:-60000}"
  export RUST_MOMENTS_DIARY_CRON_SCHEDULER_MAX_ITERATIONS="${RUST_MOMENTS_DIARY_CRON_SCHEDULER_MAX_ITERATIONS:-}"
  export STORAGE_PATH="${STORAGE_PATH:-/app/backend/storage}"
  export RUST_RUNTIME_MODE="${RUST_RUNTIME_MODE:-candidate_write}"
  exec blackbox-rust-api
}

run_rust_moments_diary_worker_claim_once() {
  export BLACKBOX_RUST_ROLE="moments-diary-worker-claim-once"
  export PYTHON_MOMENTS_WORKER_ENABLED="${PYTHON_MOMENTS_WORKER_ENABLED:-false}"
  export PYTHON_DIARY_WORKER_ENABLED="${PYTHON_DIARY_WORKER_ENABLED:-false}"
  export RUST_MOMENTS_DIARY_WORKER_CLAIM_ONCE_ENABLED="${RUST_MOMENTS_DIARY_WORKER_CLAIM_ONCE_ENABLED:-true}"
  export RUST_MOMENTS_DIARY_WORKER_MAX_EXPIRED_REQUEUES="${RUST_MOMENTS_DIARY_WORKER_MAX_EXPIRED_REQUEUES:-1}"
  export STORAGE_PATH="${STORAGE_PATH:-/app/backend/storage}"
  export RUST_RUNTIME_MODE="${RUST_RUNTIME_MODE:-candidate_write}"
  exec blackbox-rust-api
}

run_rust_moments_diary_worker_dispose_once() {
  export BLACKBOX_RUST_ROLE="moments-diary-worker-dispose-once"
  export PYTHON_MOMENTS_WORKER_ENABLED="${PYTHON_MOMENTS_WORKER_ENABLED:-false}"
  export PYTHON_DIARY_WORKER_ENABLED="${PYTHON_DIARY_WORKER_ENABLED:-false}"
  export RUST_MOMENTS_DIARY_WORKER_DISPOSE_ONCE_ENABLED="${RUST_MOMENTS_DIARY_WORKER_DISPOSE_ONCE_ENABLED:-true}"
  export RUST_MOMENTS_DIARY_WORKER_MAX_EXPIRED_REQUEUES="${RUST_MOMENTS_DIARY_WORKER_MAX_EXPIRED_REQUEUES:-1}"
  export STORAGE_PATH="${STORAGE_PATH:-/app/backend/storage}"
  export RUST_RUNTIME_MODE="${RUST_RUNTIME_MODE:-candidate_write}"
  exec blackbox-rust-api
}

run_rust_moments_diary_worker() {
  export BLACKBOX_RUST_ROLE="moments-diary-worker"
  export PYTHON_MOMENTS_WORKER_ENABLED="${PYTHON_MOMENTS_WORKER_ENABLED:-false}"
  export PYTHON_DIARY_WORKER_ENABLED="${PYTHON_DIARY_WORKER_ENABLED:-false}"
  export RUST_MOMENTS_DIARY_WORKER_ENABLED="${RUST_MOMENTS_DIARY_WORKER_ENABLED:-true}"
  export RUST_MOMENTS_DIARY_WORKER_INTERVAL_MS="${RUST_MOMENTS_DIARY_WORKER_INTERVAL_MS:-60000}"
  export RUST_MOMENTS_DIARY_WORKER_MAX_ITERATIONS="${RUST_MOMENTS_DIARY_WORKER_MAX_ITERATIONS:-}"
  export RUST_MOMENTS_DIARY_WORKER_MAX_EXPIRED_REQUEUES="${RUST_MOMENTS_DIARY_WORKER_MAX_EXPIRED_REQUEUES:-1}"
  export STORAGE_PATH="${STORAGE_PATH:-/app/backend/storage}"
  export RUST_RUNTIME_MODE="${RUST_RUNTIME_MODE:-candidate_write}"
  exec blackbox-rust-api
}

run_rust_restore_worker() {
  export BLACKBOX_RUST_ROLE="restore-worker"
  export STORAGE_PATH="${STORAGE_PATH:-/app/backend/storage}"
  export RUST_RUNTIME_MODE="${RUST_RUNTIME_MODE:-candidate_write}"
  exec blackbox-rust-api
}

run_rust_maintenance_worker() {
  export BLACKBOX_RUST_ROLE="maintenance-worker"
  export STORAGE_PATH="${STORAGE_PATH:-/app/backend/storage}"
  export RUST_RUNTIME_MODE="${RUST_RUNTIME_MODE:-candidate_write}"
  exec blackbox-rust-api
}

run_all() {
  export PYTHON_API_HOST="127.0.0.1"
  export FRONTEND_HOST="127.0.0.1"
  export RUN_DB_MIGRATIONS="${RUN_DB_MIGRATIONS:-1}"
  export STORAGE_PATH="${STORAGE_PATH:-/app/backend/storage}"
  export ENABLE_RUST_API="${ENABLE_RUST_API:-1}"
  configure_candidate_write_base_url

  run_db_migrations

  cd /app/backend
  echo "Starting backend API..."
  uvicorn app.main:app --host "$PYTHON_API_HOST" --port "${PYTHON_API_PORT:-8000}" &
  BACKEND_PID=$!

  echo "Starting TaskIQ worker..."
  taskiq worker app.taskiq_broker:broker &
  WORKER_PID=$!

  echo "Starting TaskIQ scheduler..."
  taskiq scheduler app.taskiq_scheduler:scheduler &
  SCHEDULER_PID=$!

  echo "Starting frontend..."
  cd /app/frontend
  HOSTNAME="$FRONTEND_HOST" PORT="${FRONTEND_INTERNAL_PORT:-3001}" node server.js &
  FRONTEND_PID=$!

  if [ "${ENABLE_RUST_API:-0}" = "1" ]; then
    echo "Starting Rust API lane..."
    RUST_API_BIND_ADDR="127.0.0.1:${RUST_API_PORT:-8080}" \
    RUST_RUNTIME_MODE="${RUST_RUNTIME_MODE:-candidate_write}" \
    blackbox-rust-api &
    RUST_API_PID=$!

    if [ "${RUST_RUNTIME_MODE:-candidate_write}" = "candidate_write" ]; then
      echo "Starting Rust memory writeback worker..."
      BLACKBOX_RUST_ROLE="memory-writeback-worker" \
      RUST_RUNTIME_MODE="${RUST_RUNTIME_MODE:-candidate_write}" \
      blackbox-rust-api &
      RUST_WRITEBACK_WORKER_PID=$!

      echo "Starting Rust memory rebuild worker..."
      BLACKBOX_RUST_ROLE="memory-rebuild-worker" \
      RUST_RUNTIME_MODE="${RUST_RUNTIME_MODE:-candidate_write}" \
      blackbox-rust-api &
      RUST_MEMORY_REBUILD_WORKER_PID=$!

      echo "Starting Rust export worker..."
      BLACKBOX_RUST_ROLE="export-worker" \
      RUST_RUNTIME_MODE="${RUST_RUNTIME_MODE:-candidate_write}" \
      blackbox-rust-api &
      RUST_EXPORT_WORKER_PID=$!

      echo "Starting Rust backup worker..."
      BLACKBOX_RUST_ROLE="backup-worker" \
      RUST_RUNTIME_MODE="${RUST_RUNTIME_MODE:-candidate_write}" \
      blackbox-rust-api &
      RUST_BACKUP_WORKER_PID=$!

      echo "Starting Rust restore worker..."
      BLACKBOX_RUST_ROLE="restore-worker" \
      RUST_RUNTIME_MODE="${RUST_RUNTIME_MODE:-candidate_write}" \
      blackbox-rust-api &
      RUST_RESTORE_WORKER_PID=$!

      echo "Starting Rust maintenance worker..."
      BLACKBOX_RUST_ROLE="maintenance-worker" \
      RUST_RUNTIME_MODE="${RUST_RUNTIME_MODE:-candidate_write}" \
      blackbox-rust-api &
      RUST_MAINTENANCE_WORKER_PID=$!
    else
      RUST_WRITEBACK_WORKER_PID=""
      RUST_MEMORY_REBUILD_WORKER_PID=""
      RUST_EXPORT_WORKER_PID=""
      RUST_BACKUP_WORKER_PID=""
      RUST_RESTORE_WORKER_PID=""
      RUST_MAINTENANCE_WORKER_PID=""
    fi
  else
    RUST_API_PID=""
    RUST_WRITEBACK_WORKER_PID=""
    RUST_MEMORY_REBUILD_WORKER_PID=""
    RUST_EXPORT_WORKER_PID=""
    RUST_BACKUP_WORKER_PID=""
    RUST_RESTORE_WORKER_PID=""
    RUST_MAINTENANCE_WORKER_PID=""
  fi

  echo "Starting gateway..."
  render_nginx_config
  nginx -g 'daemon off;' &
  NGINX_PID=$!

  trap 'echo "Shutting down..."; kill ${NGINX_PID:-} ${BACKEND_PID:-} ${WORKER_PID:-} ${SCHEDULER_PID:-} ${FRONTEND_PID:-} ${RUST_API_PID:-} ${RUST_WRITEBACK_WORKER_PID:-} ${RUST_MEMORY_REBUILD_WORKER_PID:-} ${RUST_EXPORT_WORKER_PID:-} ${RUST_BACKUP_WORKER_PID:-} ${RUST_RESTORE_WORKER_PID:-} ${RUST_MAINTENANCE_WORKER_PID:-} 2>/dev/null || true; wait || true; exit 0' SIGTERM SIGINT

  wait -n $NGINX_PID $BACKEND_PID $WORKER_PID $SCHEDULER_PID $FRONTEND_PID ${RUST_API_PID:-} ${RUST_WRITEBACK_WORKER_PID:-} ${RUST_MEMORY_REBUILD_WORKER_PID:-} ${RUST_EXPORT_WORKER_PID:-} ${RUST_BACKUP_WORKER_PID:-} ${RUST_RESTORE_WORKER_PID:-} ${RUST_MAINTENANCE_WORKER_PID:-} 2>/dev/null || true
  EXIT_CODE=$?

  kill ${NGINX_PID:-} ${BACKEND_PID:-} ${WORKER_PID:-} ${SCHEDULER_PID:-} ${FRONTEND_PID:-} ${RUST_API_PID:-} ${RUST_WRITEBACK_WORKER_PID:-} ${RUST_MEMORY_REBUILD_WORKER_PID:-} ${RUST_EXPORT_WORKER_PID:-} ${RUST_BACKUP_WORKER_PID:-} ${RUST_RESTORE_WORKER_PID:-} ${RUST_MAINTENANCE_WORKER_PID:-} 2>/dev/null || true
  wait || true
  exit $EXIT_CODE
}

case "$ROLE" in
  api)
    run_api
    ;;
  worker)
    run_worker
    ;;
  scheduler)
    run_scheduler
    ;;
  frontend)
    run_frontend
    ;;
  gateway)
    run_gateway
    ;;
  rust-api)
    run_rust_api
    ;;
  rust-memory-writeback-worker)
    run_rust_memory_writeback_worker
    ;;
  rust-memory-rebuild-worker)
    run_rust_memory_rebuild_worker
    ;;
  rust-export-worker)
    run_rust_export_worker
    ;;
  rust-backup-worker)
    run_rust_backup_worker
    ;;
  rust-backup-cron-scheduler-once)
    run_rust_backup_cron_scheduler_once
    ;;
  rust-backup-cron-scheduler)
    run_rust_backup_cron_scheduler
    ;;
  rust-moments-diary-cron-scheduler-preview)
    run_rust_moments_diary_cron_scheduler_preview
    ;;
  rust-moments-diary-cron-scheduler-enqueue-once)
    run_rust_moments_diary_cron_scheduler_enqueue_once
    ;;
  rust-moments-diary-cron-scheduler-duplicate-probe)
    run_rust_moments_diary_cron_scheduler_duplicate_probe
    ;;
  rust-moments-diary-cron-scheduler)
    run_rust_moments_diary_cron_scheduler
    ;;
  rust-moments-diary-worker-claim-once)
    run_rust_moments_diary_worker_claim_once
    ;;
  rust-moments-diary-worker-dispose-once)
    run_rust_moments_diary_worker_dispose_once
    ;;
  rust-moments-diary-worker)
    run_rust_moments_diary_worker
    ;;
  rust-restore-worker)
    run_rust_restore_worker
    ;;
  rust-maintenance-worker)
    run_rust_maintenance_worker
    ;;
  all)
    run_all
    ;;
  *)
    echo "Unknown BLACKBOX_RUNTIME_ROLE: $ROLE" >&2
    exit 1
    ;;
esac
