#!/bin/bash
# 将 ios/Contracts/openapi.json 同步进本包 target 源码目录。
#
# 原因:SPM build tool plugin 的沙箱只允许读取包目录内的文件,
# 无法直接消费包外的 ios/Contracts/openapi.json,因此这里放一份拷贝。
# ios/Contracts/openapi.json 是唯一事实来源,本文件是派生拷贝。
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cp "$SCRIPT_DIR/../../../Contracts/openapi.json" \
   "$SCRIPT_DIR/../Sources/Networking/openapi.json"
echo "synced ios/Contracts/openapi.json -> Packages/Networking/Sources/Networking/openapi.json"
