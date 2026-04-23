#!/usr/bin/env bash

set -euo pipefail

readonly SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
. "$SCRIPT_DIR/lib/dev-mac-common.sh"

rollback_startup() {
  log_warn "启动失败，正在回滚已拉起的进程 ..."
  stop_managed_processes || true
  stop_docker_infra || true
}

main() {
  printf '[BlackBox] 启动 macOS 开发环境\n'

  trap rollback_startup ERR INT TERM

  ensure_prerequisites
  ensure_docker_engine
  ensure_env_files
  load_dev_env
  bootstrap_if_missing

  log_step "清理旧的开发进程 ..."
  stop_managed_processes
  assert_port_free "$BACKEND_PORT"
  assert_port_free "$FRONTEND_PORT"
  if rust_candidate_write_enabled; then
    assert_port_free "$RUST_API_PORT"
  fi

  log_step "启动 Docker 开发基础设施 ..."
  compose_dev up -d
  wait_for_postgres

  log_step "执行数据库迁移 ..."
  (cd "$ROOT_DIR" && make dev-migrate)

  log_step "启动后端 / Worker / Scheduler / 前端 ..."
  start_make_target "dev-backend" "$RUN_DIR/backend.log" BACKEND_PID_VALUE
  if rust_candidate_write_enabled; then
    start_make_target "dev-rust-api" "$RUN_DIR/rust-api.log" RUST_API_PID_VALUE
    start_make_target "dev-rust-memory-writeback-worker" "$RUN_DIR/rust-writeback-worker.log" RUST_WRITEBACK_WORKER_PID_VALUE
    start_make_target "dev-rust-export-worker" "$RUN_DIR/rust-export-worker.log" RUST_EXPORT_WORKER_PID_VALUE
    start_make_target "dev-rust-backup-worker" "$RUN_DIR/rust-backup-worker.log" RUST_BACKUP_WORKER_PID_VALUE
  fi
  start_make_target "dev-worker" "$RUN_DIR/worker.log" WORKER_PID_VALUE
  start_make_target "dev-scheduler" "$RUN_DIR/scheduler.log" SCHEDULER_PID_VALUE
  start_make_target "dev-frontend" "$RUN_DIR/frontend.log" FRONTEND_PID_VALUE
  save_state_file

  wait_for_http "Backend" "http://127.0.0.1:${BACKEND_PORT}/docs" "20"
  if rust_candidate_write_enabled; then
    wait_for_http "Rust API" "http://127.0.0.1:${RUST_API_PORT}/health" "20"
  fi
  wait_for_http "Frontend" "http://127.0.0.1:${FRONTEND_PORT}" "30"

  trap - ERR INT TERM

  printf '[Done] 开发环境已启动\n'
  printf '  Backend:  http://localhost:%s\n' "$BACKEND_PORT"
  if rust_candidate_write_enabled; then
    printf '  Rust API: http://localhost:%s\n' "$RUST_API_PORT"
  fi
  printf '  Frontend: http://localhost:%s\n' "$FRONTEND_PORT"
  printf '  Logs:     %s\n' "$RUN_DIR"
}

main "$@"
