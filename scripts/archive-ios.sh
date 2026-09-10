#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
archive_input="${IOS_ARCHIVE_PATH:-build/ios/BlackBox.xcarchive}"
api_base_url="${IOS_API_BASE_URL:-}"

if [[ -z "$api_base_url" ]]; then
  echo "IOS_API_BASE_URL is required and must be an absolute HTTPS URL." >&2
  exit 1
fi

case "$archive_input" in
  /*) archive_path="$archive_input" ;;
  *) archive_path="$repo_root/$archive_input" ;;
esac

if [[ -e "$archive_path" ]]; then
  echo "Archive output already exists: $archive_path" >&2
  echo "Choose a new IOS_ARCHIVE_PATH or remove the existing output explicitly." >&2
  exit 1
fi

temp_dir="$(mktemp -d "${TMPDIR:-/tmp}/blackbox-ios-archive.XXXXXX")"
trap 'rm -rf "$temp_dir"' EXIT
api_url_validator="$temp_dir/validate-ios-api-url"

xcrun swiftc \
  "$repo_root/ios/BlackBox/App/AppConfiguration.swift" \
  "$repo_root/scripts/validate-ios-api-url.swift" \
  -o "$api_url_validator"
if ! "$api_url_validator" "$api_base_url"; then
  echo "IOS_API_BASE_URL must satisfy the Prod AppConfiguration rules." >&2
  exit 1
fi

icon_path="$repo_root/ios/BlackBox/Assets.xcassets/AppIcon.appiconset/AppIcon.png"
if [[ ! -f "$icon_path" ]]; then
  echo "AppIcon source is missing: $icon_path" >&2
  exit 1
fi

icon_width="$(sips -g pixelWidth "$icon_path" 2>/dev/null | awk '/pixelWidth:/ { print $2 }')"
icon_height="$(sips -g pixelHeight "$icon_path" 2>/dev/null | awk '/pixelHeight:/ { print $2 }')"
icon_alpha="$(sips -g hasAlpha "$icon_path" 2>/dev/null | awk '/hasAlpha:/ { print $2 }')"
if [[ "$icon_width" != "1024" || "$icon_height" != "1024" || "$icon_alpha" != "no" ]]; then
  echo "AppIcon must be a 1024x1024 PNG without alpha; got ${icon_width}x${icon_height}, hasAlpha=$icon_alpha." >&2
  exit 1
fi

mkdir -p "$(dirname "$archive_path")"
archive_log="$temp_dir/archive.log"

set -o pipefail
xcodebuild \
  -project "$repo_root/ios/BlackBox.xcodeproj" \
  -scheme BlackBox-Prod \
  -configuration Prod \
  -destination 'generic/platform=iOS' \
  -archivePath "$archive_path" \
  API_BASE_URL="$api_base_url" \
  CODE_SIGNING_ALLOWED=NO \
  CODE_SIGNING_REQUIRED=NO \
  archive 2>&1 | tee "$archive_log"

if grep -Eqi 'Schema "null" is not supported|All (interface )?orientations.*must be supported' "$archive_log"; then
  echo "Archive log contains a forbidden OpenAPI or orientation warning." >&2
  exit 1
fi

app_path="$archive_path/Products/Applications/BlackBox.app"
info_plist="$app_path/Info.plist"
if [[ ! -f "$info_plist" ]]; then
  echo "Archived app Info.plist not found: $info_plist" >&2
  exit 1
fi

read_plist_value() {
  /usr/libexec/PlistBuddy -c "Print :$1" "$info_plist"
}

assert_plist_value() {
  local key="$1"
  local expected="$2"
  local actual
  actual="$(read_plist_value "$key")"
  if [[ "$actual" != "$expected" ]]; then
    echo "Archive Info.plist mismatch for $key: expected '$expected', got '$actual'." >&2
    exit 1
  fi
}

assert_plist_value CFBundleIdentifier com.henmie.blackbox
assert_plist_value CFBundleShortVersionString 0.5.0
assert_plist_value CFBundleVersion 1
assert_plist_value MinimumOSVersion 26.0
assert_plist_value API_BASE_URL "$api_base_url"
assert_plist_value ALLOW_INSECURE_LOCAL_API false

if /usr/libexec/PlistBuddy -c 'Print :NSAppTransportSecurity' "$info_plist" >/dev/null 2>&1; then
  echo "Prod archive must not contain NSAppTransportSecurity exceptions." >&2
  exit 1
fi

if [[ ! -f "$app_path/Assets.car" ]] \
  || [[ -z "$(find "$app_path" -maxdepth 1 -type f -name 'AppIcon*.png' -print -quit)" ]]; then
  echo "Compiled AppIcon was not found in the archive." >&2
  exit 1
fi

if [[ -e "$app_path/_CodeSignature" || -e "$app_path/embedded.mobileprovision" ]] \
  || codesign --verify "$app_path" >/dev/null 2>&1; then
  echo "Archive unexpectedly contains a signing identity or provisioning data." >&2
  exit 1
fi

archive_info="$archive_path/Info.plist"
# Xcode 26 在 CODE_SIGNING_ALLOWED=NO 下仍会写入这两个键,但**值为空串**——
# 空值表示"没有签名身份",不违规。所以只在键存在且非空时才判定违规
# (上面的 _CodeSignature / embedded.mobileprovision / codesign --verify 才是
#  判断是否真的未签名的实质检查)。
for signing_key in SigningIdentity Team; do
  signing_value="$(/usr/libexec/PlistBuddy -c "Print :ApplicationProperties:$signing_key" "$archive_info" 2>/dev/null || true)"
  if [[ -n "${signing_value//[[:space:]]/}" ]]; then
    echo "Archive metadata unexpectedly contains ApplicationProperties.$signing_key: $signing_value" >&2
    exit 1
  fi
done

echo "Unsigned iOS archive gate passed: $archive_path"
