#!/bin/bash
set -euo pipefail

export STORAGE_PATH="${STORAGE_PATH:-/app/storage}"
export RUST_API_BIND_ADDR="${RUST_API_BIND_ADDR:-0.0.0.0:${RUST_API_PORT:-8080}}"

case "${BLACKBOX_RUNTIME_ROLE:-api}" in
  api)
    exec blackbox-api
    ;;
  worker)
    : "${BLACKBOX_WORKER_KIND:?BLACKBOX_WORKER_KIND is required for worker role}"
    exec blackbox-worker
    ;;
  scheduler)
    : "${BLACKBOX_SCHEDULER_KIND:?BLACKBOX_SCHEDULER_KIND is required for scheduler role}"
    exec blackbox-scheduler
    ;;
  *)
    echo "Unknown BLACKBOX_RUNTIME_ROLE: ${BLACKBOX_RUNTIME_ROLE}" >&2
    exit 1
    ;;
esac
