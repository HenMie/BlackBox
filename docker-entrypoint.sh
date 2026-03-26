#!/bin/bash
set -euo pipefail

ROLE="${BLACKBOX_RUNTIME_ROLE:-all}"

run_db_migrations() {
  if [ "${RUN_DB_MIGRATIONS:-0}" = "1" ]; then
    echo "Running database migrations..."
    cd /app/backend
    alembic upgrade head
  fi
}

render_nginx_config() {
  local default_api_upstream default_frontend_upstream rust_api_upstream

  if [ "$ROLE" = "all" ]; then
    default_api_upstream="127.0.0.1:${PYTHON_API_PORT:-8000}"
    default_frontend_upstream="127.0.0.1:${FRONTEND_INTERNAL_PORT:-3001}"
    rust_api_upstream="127.0.0.1:${RUST_API_PORT:-8080}"
  else
    default_api_upstream="blackbox-api:${PYTHON_API_PORT:-8000}"
    default_frontend_upstream="blackbox-frontend:${FRONTEND_INTERNAL_PORT:-3001}"
    rust_api_upstream="blackbox-rust-api:${RUST_API_PORT:-8080}"
  fi

  export FRONTEND_UPSTREAM="${FRONTEND_UPSTREAM:-$default_frontend_upstream}"
  export DEFAULT_API_UPSTREAM="${DEFAULT_API_UPSTREAM:-$default_api_upstream}"
  export CHAT_API_UPSTREAM="${CHAT_API_UPSTREAM:-$DEFAULT_API_UPSTREAM}"
  export TOKEN_USAGE_API_UPSTREAM="${TOKEN_USAGE_API_UPSTREAM:-$DEFAULT_API_UPSTREAM}"
  export MEMORY_WRITEBACK_API_UPSTREAM="${MEMORY_WRITEBACK_API_UPSTREAM:-$DEFAULT_API_UPSTREAM}"
  export RUST_API_UPSTREAM="${RUST_API_UPSTREAM:-$rust_api_upstream}"

  envsubst '
    ${FRONTEND_UPSTREAM}
    ${DEFAULT_API_UPSTREAM}
    ${CHAT_API_UPSTREAM}
    ${TOKEN_USAGE_API_UPSTREAM}
    ${MEMORY_WRITEBACK_API_UPSTREAM}
    ${RUST_API_UPSTREAM}
  ' < /app/nginx.conf.template > /etc/nginx/nginx.conf
}

run_api() {
  run_db_migrations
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
  export RUST_RUNTIME_MODE="${RUST_RUNTIME_MODE:-shadow}"
  exec blackbox-rust-api
}

run_all() {
  export PYTHON_API_HOST="127.0.0.1"
  export FRONTEND_HOST="127.0.0.1"
  export RUN_DB_MIGRATIONS="${RUN_DB_MIGRATIONS:-1}"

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
    RUST_RUNTIME_MODE="${RUST_RUNTIME_MODE:-shadow}" \
    blackbox-rust-api &
    RUST_API_PID=$!
  else
    RUST_API_PID=""
  fi

  echo "Starting gateway..."
  render_nginx_config
  nginx -g 'daemon off;' &
  NGINX_PID=$!

  trap 'echo "Shutting down..."; kill ${NGINX_PID:-} ${BACKEND_PID:-} ${WORKER_PID:-} ${SCHEDULER_PID:-} ${FRONTEND_PID:-} ${RUST_API_PID:-} 2>/dev/null || true; wait || true; exit 0' SIGTERM SIGINT

  wait -n $NGINX_PID $BACKEND_PID $WORKER_PID $SCHEDULER_PID $FRONTEND_PID ${RUST_API_PID:-} 2>/dev/null || true
  EXIT_CODE=$?

  kill ${NGINX_PID:-} ${BACKEND_PID:-} ${WORKER_PID:-} ${SCHEDULER_PID:-} ${FRONTEND_PID:-} ${RUST_API_PID:-} 2>/dev/null || true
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
  all)
    run_all
    ;;
  *)
    echo "Unknown BLACKBOX_RUNTIME_ROLE: $ROLE" >&2
    exit 1
    ;;
esac
