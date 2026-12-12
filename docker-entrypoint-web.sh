#!/bin/bash
set -euo pipefail

ROLE="${BLACKBOX_RUNTIME_ROLE:-frontend}"

render_nginx_config() {
  FRONTEND_UPSTREAM="${FRONTEND_UPSTREAM:-}"
  RUST_API_UPSTREAM="${RUST_API_UPSTREAM:-}"
  while [[ "$FRONTEND_UPSTREAM" == */ ]]; do
    FRONTEND_UPSTREAM="${FRONTEND_UPSTREAM%/}"
  done
  while [[ "$RUST_API_UPSTREAM" == */ ]]; do
    RUST_API_UPSTREAM="${RUST_API_UPSTREAM%/}"
  done
  : "${FRONTEND_UPSTREAM:?FRONTEND_UPSTREAM is required for gateway role}"
  : "${RUST_API_UPSTREAM:?RUST_API_UPSTREAM is required for gateway role}"
  export FRONTEND_UPSTREAM RUST_API_UPSTREAM

  envsubst '
    ${FRONTEND_UPSTREAM}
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
