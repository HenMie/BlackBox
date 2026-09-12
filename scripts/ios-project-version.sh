#!/usr/bin/env bash
#
# 打印 ios/project.yml 里的版本定值(单一事实来源),供归档/打包/发布流程断言。
#
# 用法:
#   ./scripts/ios-project-version.sh            # 两行:marketing<TAB>build
#   ./scripts/ios-project-version.sh marketing  # 只输出 MARKETING_VERSION
#   ./scripts/ios-project-version.sh build      # 只输出 CURRENT_PROJECT_VERSION
#
# 严格语义:取值必须恰好出现一次,否则以非 0 退出(不做默认值兜底)。
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
project_file="$repo_root/ios/project.yml"

fail() {
  echo "error: $*" >&2
  exit 1
}

project_setting() {
  local key="$1" values count
  [[ -f "$project_file" ]] || fail "project file not found: $project_file"
  values="$(awk -v key="$key" '
    $1 == key ":" {
      value = $2
      gsub(/"/, "", value)
      print value
    }
  ' "$project_file")"
  count="$(printf '%s\n' "$values" | grep -c . || true)"
  if [[ "$count" != "1" ]]; then
    fail "expected exactly one '$key' entry in $project_file, found $count"
  fi
  printf '%s' "$values"
}

marketing_version="$(project_setting MARKETING_VERSION)"
build_version="$(project_setting CURRENT_PROJECT_VERSION)"

case "${1:-all}" in
all)
  [[ $# -le 1 ]] || fail "unknown argument: $2"
  printf '%s\t%s\n' "$marketing_version" "$build_version"
  ;;
marketing)
  printf '%s\n' "$marketing_version"
  ;;
build)
  printf '%s\n' "$build_version"
  ;;
*)
  fail "unknown argument: $1 (supported: marketing, build)"
  ;;
esac
