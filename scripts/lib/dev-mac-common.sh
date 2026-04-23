#!/usr/bin/env bash
readonly SCRIPT_LIB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
readonly SCRIPTS_DIR="$(cd "$SCRIPT_LIB_DIR/.." && pwd)"
readonly ROOT_DIR="$(cd "$SCRIPTS_DIR/.." && pwd)"
readonly RUN_DIR="$ROOT_DIR/.zcf/run"
readonly STATE_FILE="$RUN_DIR/dev-mac.state"
readonly DEV_ENV_FILE="$ROOT_DIR/.env.dev"
readonly DEV_ENV_TEMPLATE="$ROOT_DIR/.env.dev.example"
readonly BACKEND_ENV_FILE="$ROOT_DIR/backend/.env"
readonly COMPOSE_FILE="$ROOT_DIR/docker-compose.dev.yml"
readonly DEFAULT_BACKEND_PORT=8000
readonly DEFAULT_FRONTEND_PORT=3000
readonly DEFAULT_RUST_API_PORT=8080
readonly DEFAULT_POSTGRES_USER="blackbox"
BACKEND_PORT="$DEFAULT_BACKEND_PORT"
FRONTEND_PORT="$DEFAULT_FRONTEND_PORT"
RUST_API_PORT="$DEFAULT_RUST_API_PORT"
POSTGRES_USER_NAME="$DEFAULT_POSTGRES_USER"
log_step() { printf '[Step] %s\n' "$1"; }
log_info() { printf '[Info] %s\n' "$1"; }
log_warn() { printf '[Warn] %s\n' "$1" >&2; }
ensure_run_dir() { mkdir -p "$RUN_DIR"; }

require_command() {
  local command_name="$1"
  local message="$2"
  if command -v "$command_name" >/dev/null 2>&1; then
    return 0
  fi
  log_warn "$message"
  return 1
}
ensure_prerequisites() {
  require_command "docker" "未找到 docker，请先启动 Docker Desktop。" &&
    require_command "make" "未找到 make，请先安装 Xcode Command Line Tools。" &&
    require_command "python3" "未找到 python3，请先安装 Python 3.12+。" &&
    require_command "npm" "未找到 npm，请先安装 Node.js 20+。" &&
    require_command "curl" "未找到 curl，请检查 macOS 命令行环境。" &&
    require_command "lsof" "未找到 lsof，无法检测端口占用。" &&
    require_command "pgrep" "未找到 pgrep，无法停止子进程。"

  docker compose version >/dev/null 2>&1 ||
    { log_warn "docker compose 不可用，请确认 Docker Compose v2 已启用。"; return 1; }
  [ -f "$COMPOSE_FILE" ] ||
    { log_warn "缺少 docker-compose.dev.yml。"; return 1; }
  [ -f "$ROOT_DIR/frontend/package.json" ] ||
    { log_warn "缺少 frontend/package.json。"; return 1; }
  [ -f "$ROOT_DIR/backend/alembic.ini" ] ||
    { log_warn "缺少 backend/alembic.ini。"; return 1; }
}
ensure_docker_engine() {
  docker info >/dev/null 2>&1 && return 0
  log_warn "Docker Engine 未就绪，请先手动启动 Docker Desktop。"
  return 1
}
ensure_env_files() {
  if [ ! -f "$DEV_ENV_FILE" ]; then
    [ -f "$DEV_ENV_TEMPLATE" ] ||
      { log_warn "缺少 .env.dev 与模板 .env.dev.example。"; return 1; }
    cp "$DEV_ENV_TEMPLATE" "$DEV_ENV_FILE"
    log_info "已从 .env.dev.example 创建 .env.dev"
  fi
  cp "$DEV_ENV_FILE" "$BACKEND_ENV_FILE"
  log_info "已同步 .env.dev -> backend/.env"
}
read_env_value() {
  local key="$1"
  local raw_line=""
  raw_line="$(
    awk -F= -v target="$key" '
      $1 ~ "^[[:space:]]*" target "[[:space:]]*$" {
        sub(/^[^=]*=/, "", $0)
        print $0
      }
    ' "$DEV_ENV_FILE" | tail -n 1
  )"
  [ -n "$raw_line" ] || return 1
  raw_line="$(printf '%s' "$raw_line" | sed 's/^[[:space:]]*//; s/[[:space:]]*$//')"
  raw_line="${raw_line#\"}"
  raw_line="${raw_line%\"}"
  raw_line="${raw_line#\'}"
  raw_line="${raw_line%\'}"
  printf '%s\n' "$raw_line"
}
load_dev_env() {
  local port_value=""
  [ -f "$DEV_ENV_FILE" ] || return 0
  port_value="$(read_env_value "BACKEND_PORT" || true)"
  [ -n "$port_value" ] && BACKEND_PORT="$port_value"
  port_value="$(read_env_value "FRONTEND_PORT" || true)"
  [ -n "$port_value" ] && FRONTEND_PORT="$port_value"
  port_value="$(read_env_value "RUST_API_PORT" || true)"
  [ -n "$port_value" ] && RUST_API_PORT="$port_value"
  port_value="$(read_env_value "POSTGRES_USER" || true)"
  [ -n "$port_value" ] && POSTGRES_USER_NAME="$port_value"
}
rust_candidate_write_enabled() {
  [ -f "$DEV_ENV_FILE" ] || return 1
  local mode=""
  mode="$(read_env_value "RUST_RUNTIME_MODE" || true)"
  [ "$mode" = "candidate_write" ]
}
bootstrap_if_missing() {
  local needs_setup=0
  [ -x "$ROOT_DIR/backend/.venv/bin/python" ] || needs_setup=1
  [ -d "$ROOT_DIR/frontend/node_modules" ] || needs_setup=1
  [ "$needs_setup" -eq 0 ] && return 0
  log_step "检测到缺失依赖，执行 make dev-setup ..."
  (cd "$ROOT_DIR" && make dev-setup)
}
compose_dev() {
  (
    cd "$ROOT_DIR" &&
      docker compose --env-file "$DEV_ENV_FILE" -f "$COMPOSE_FILE" "$@"
  )
}
wait_for_postgres() {
  local attempt=1
  while [ "$attempt" -le 20 ]; do
    if compose_dev exec -T postgres pg_isready -U "$POSTGRES_USER_NAME" \
      >/dev/null 2>&1; then
      log_info "Postgres 已就绪。"
      return 0
    fi
    log_info "等待 Postgres (${attempt}/20) ..."
    sleep 2
    attempt=$((attempt + 1))
  done
  log_warn "Postgres 未在预期时间内就绪。"
  return 1
}
http_status_code() {
  local code=""
  code="$(curl -sS -L -o /dev/null -w '%{http_code}' --max-time 3 "$1" 2>/dev/null || true)"
  case "$code" in
    [1-5][0-9][0-9]) printf '%s\n' "$code" ;;
    *) printf '000\n' ;;
  esac
}
wait_for_http() {
  local name="$1"
  local url="$2"
  local max_attempts="$3"
  local attempt=1
  local code="000"
  while [ "$attempt" -le "$max_attempts" ]; do
    code="$(http_status_code "$url")"
    if [ "$code" != "000" ]; then
      log_info "$name 已就绪：HTTP $code"
      return 0
    fi
    log_info "等待 $name (${attempt}/${max_attempts}) ..."
    sleep 2
    attempt=$((attempt + 1))
  done
  log_warn "$name 健康检查失败：$url"
  return 1
}
save_state_file() {
  ensure_run_dir
  cat >"$STATE_FILE" <<EOF
UPDATED_AT=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
BACKEND_PID=${BACKEND_PID_VALUE:-}
FRONTEND_PID=${FRONTEND_PID_VALUE:-}
RUST_API_PID=${RUST_API_PID_VALUE:-}
RUST_WRITEBACK_WORKER_PID=${RUST_WRITEBACK_WORKER_PID_VALUE:-}
RUST_EXPORT_WORKER_PID=${RUST_EXPORT_WORKER_PID_VALUE:-}
RUST_BACKUP_WORKER_PID=${RUST_BACKUP_WORKER_PID_VALUE:-}
WORKER_PID=${WORKER_PID_VALUE:-}
SCHEDULER_PID=${SCHEDULER_PID_VALUE:-}
EOF
}
load_state_file() {
  [ -f "$STATE_FILE" ] || return 1
  # shellcheck disable=SC1090
  . "$STATE_FILE"
}
clear_state_file() { rm -f "$STATE_FILE"; }
is_pid_running() { kill -0 "$1" >/dev/null 2>&1; }
collect_descendants() {
  local parent_pid="$1"
  local child_pid=""
  while IFS= read -r child_pid; do
    [ -n "$child_pid" ] || continue
    printf '%s\n' "$child_pid"
    collect_descendants "$child_pid"
  done <<EOF
$(pgrep -P "$parent_pid" 2>/dev/null || true)
EOF
}
kill_pid_if_running() {
  local pid="$1"
  local signal_name="$2"
  is_pid_running "$pid" || return 0
  kill "-$signal_name" "$pid" >/dev/null 2>&1 || true
}
kill_process_tree() {
  local root_pid="$1"
  local child_pid=""
  is_pid_running "$root_pid" || return 0
  for child_pid in $(collect_descendants "$root_pid" | sort -rn | uniq); do
    kill_pid_if_running "$child_pid" "TERM"
  done
  kill_pid_if_running "$root_pid" "TERM"
  sleep 1

  for child_pid in $(collect_descendants "$root_pid" | sort -rn | uniq); do
    kill_pid_if_running "$child_pid" "KILL"
  done
  kill_pid_if_running "$root_pid" "KILL"
}
port_listener_pids() { lsof -tiTCP:"$1" -sTCP:LISTEN 2>/dev/null | sort -u || true; }
path_belongs_to_repo() {
  case "$1" in
    "$ROOT_DIR"|"$ROOT_DIR"/*) return 0
      ;;
    *)
      return 1
      ;;
  esac
}
process_cwd() {
  local pid="$1"
  local line=""
  while IFS= read -r line; do
    case "$line" in
      n*)
        printf '%s\n' "${line#n}"
        return 0
        ;;
    esac
  done <<EOF
$(lsof -a -p "$pid" -d cwd -Fn 2>/dev/null || true)
EOF
  return 1
}
process_belongs_to_repo() {
  local pid="$1"
  local command_line="$2"
  local cwd=""
  case "$command_line" in
    *"$ROOT_DIR"*)
      return 0
      ;;
  esac
  cwd="$(process_cwd "$pid" || true)"
  [ -n "$cwd" ] && path_belongs_to_repo "$cwd" && return 0
  return 1
}
stop_port_listeners() {
  local port="$1"
  local pid=""
  local command_line=""
  while IFS= read -r pid; do
    [ -n "$pid" ] || continue
    is_pid_running "$pid" || continue
    command_line="$(ps -p "$pid" -o command= 2>/dev/null || true)"
    is_pid_running "$pid" || continue
    if process_belongs_to_repo "$pid" "$command_line"; then
      kill_process_tree "$pid"
    else
      log_warn "端口 $port 被外部进程占用，未强制停止：PID $pid"
    fi
  done <<EOF
$(port_listener_pids "$port")
EOF
}
stop_taskiq_processes() {
  local pattern="$1"
  local pid=""
  local command_line=""
  while IFS= read -r pid; do
    [ -n "$pid" ] || continue
    is_pid_running "$pid" || continue
    command_line="$(ps -p "$pid" -o command= 2>/dev/null || true)"
    is_pid_running "$pid" || continue
    process_belongs_to_repo "$pid" "$command_line" || continue
    kill_process_tree "$pid"
  done <<EOF
$(pgrep -f "$pattern" 2>/dev/null || true)
EOF
}
stop_managed_processes() {
  local pid=""
  if load_state_file; then
    for pid in "${BACKEND_PID:-}" "${FRONTEND_PID:-}" \
      "${RUST_API_PID:-}" "${RUST_WRITEBACK_WORKER_PID:-}" \
      "${RUST_EXPORT_WORKER_PID:-}" "${RUST_BACKUP_WORKER_PID:-}" \
      "${WORKER_PID:-}" "${SCHEDULER_PID:-}"; do
      [ -n "$pid" ] || continue
      kill_process_tree "$pid"
    done
  fi

  stop_port_listeners "$BACKEND_PORT"
  stop_port_listeners "$FRONTEND_PORT"
  stop_port_listeners "$RUST_API_PORT"
  stop_taskiq_processes "app.taskiq_broker:broker"
  stop_taskiq_processes "app.taskiq_scheduler:scheduler"
  clear_state_file
}
assert_port_free() {
  local port="$1"
  local pid=""
  local command_line=""
  while IFS= read -r pid; do
    [ -n "$pid" ] || continue
    command_line="$(ps -p "$pid" -o command= 2>/dev/null || true)"
    log_warn "端口 $port 仍被占用：PID $pid ${command_line}"
    return 1
  done <<EOF
$(port_listener_pids "$port")
EOF
}
stop_docker_infra() {
  if ! command -v docker >/dev/null 2>&1; then
    return 0
  fi
  if ! docker info >/dev/null 2>&1; then
    log_warn "Docker Engine 不可用，跳过 docker compose down。"
    return 0
  fi
  log_step "停止 Docker 开发基础设施 ..."
  compose_dev down
}
start_make_target() {
  local target="$1"
  local log_file="$2"
  local pid_var_name="$3"
  ensure_run_dir
  nohup bash -lc 'cd "$1" && exec make "$2"' _ "$ROOT_DIR" "$target" \
    </dev/null >"$log_file" 2>&1 &
  printf -v "$pid_var_name" '%s' "$!"
}
