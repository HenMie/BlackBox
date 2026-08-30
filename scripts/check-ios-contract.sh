#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

for command_name in cargo jq; do
  if ! command -v "$command_name" >/dev/null 2>&1; then
    echo "Required command not found: $command_name" >&2
    exit 1
  fi
done

temp_dir="$(mktemp -d "${TMPDIR:-/tmp}/blackbox-ios-contract.XXXXXX")"
trap 'rm -rf "$temp_dir"' EXIT
generated_contract="$temp_dir/openapi.json"

cargo run \
  --quiet \
  --manifest-path "$repo_root/rust/Cargo.toml" \
  -p blackbox-api-shell \
  --bin dump-openapi \
  -- "$generated_contract"

contract_copies=(
  "$repo_root/docs/backend-rust/openapi-mvp.json"
  "$repo_root/ios/Contracts/openapi.json"
  "$repo_root/ios/Packages/Networking/Sources/Networking/openapi.json"
)

for contract_copy in "${contract_copies[@]}"; do
  if ! jq -e -s '.[0] == .[1]' "$generated_contract" "$contract_copy" >/dev/null; then
    echo "OpenAPI contract drift detected: $contract_copy" >&2
    exit 1
  fi
done

if ! jq -e '
  .components.schemas.UserUpdate as $user_update
  | .paths["/api/v1/stickers/match"].get.responses as $sticker_responses
  | (($user_update.required // []) | index("display_settings") | not)
    and ($user_update.properties.display_settings["$ref"] == "#/components/schemas/DisplaySettings")
    and ($user_update.properties.display_settings | has("oneOf") | not)
    and ($sticker_responses["200"].content["application/json"].schema["$ref"] == "#/components/schemas/StickerMatchResult")
    and ($sticker_responses | has("204"))
    and ([.. | objects | select(has("oneOf")) | .oneOf[]? | select(.type? == "null")] | length == 0)
' "$generated_contract" >/dev/null; then
  echo "Generated OpenAPI does not satisfy the iOS generator contract." >&2
  exit 1
fi

echo "iOS OpenAPI contract is synchronized and generator-compatible."
