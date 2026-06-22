#!/bin/bash
set -euo pipefail

ROLE="${BLACKBOX_RUNTIME_ROLE:-frontend}"

render_nginx_config() {
  local default_frontend_upstream rust_api_upstream

  if [ "$ROLE" = "all" ]; then
    default_frontend_upstream="127.0.0.1:${FRONTEND_INTERNAL_PORT:-3001}"
    rust_api_upstream="127.0.0.1:${RUST_API_PORT:-8080}"
  else
    default_frontend_upstream="blackbox-frontend:${FRONTEND_INTERNAL_PORT:-3001}"
    rust_api_upstream="blackbox-rust-api:${RUST_API_PORT:-8080}"
  fi

  export FRONTEND_UPSTREAM="${FRONTEND_UPSTREAM:-$default_frontend_upstream}"
  export RUST_API_UPSTREAM="${RUST_API_UPSTREAM:-$rust_api_upstream}"
  export DEFAULT_API_UPSTREAM="${DEFAULT_API_UPSTREAM:-$RUST_API_UPSTREAM}"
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

case "$ROLE" in
  frontend)
    run_frontend
    ;;
  gateway)
    run_gateway
    ;;
  *)
    echo "Unknown web BLACKBOX_RUNTIME_ROLE: $ROLE" >&2
    exit 1
    ;;
esac
