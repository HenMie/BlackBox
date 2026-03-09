#!/usr/bin/env bash

set -euo pipefail

readonly SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
. "$SCRIPT_DIR/lib/dev-mac-common.sh"

main() {
  printf '[BlackBox] 停止 macOS 开发环境\n'

  ensure_run_dir
  load_dev_env

  log_step "停止受管开发进程 ..."
  stop_managed_processes
  stop_docker_infra

  printf '[Done] 开发环境已停止\n'
}

main "$@"
