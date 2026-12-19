#!/usr/bin/env bash
set -euo pipefail

# 产出无签名 Prod archive 并校验其产物契约。
#
# 环境变量:
#   IOS_API_BASE_URL               可选;注入 Prod API 地址(绝对 HTTPS)。
#                                  留空 = 不内置地址,app 首次启动进入独立服务器设置页。
#   IOS_ARCHIVE_PATH               默认 build/ios/BlackBox.xcarchive
#   IOS_EXPECTED_MARKETING_VERSION 可选;默认取 ios/project.yml 的 MARKETING_VERSION
#   IOS_EXPECTED_BUILD_VERSION     可选;默认取 ios/project.yml 的 CURRENT_PROJECT_VERSION
#
# 发布流程用 tag 推导的版本覆盖 IOS_EXPECTED_* ,保证产物版本与 tag 一致。

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
archive_input="${IOS_ARCHIVE_PATH:-build/ios/BlackBox.xcarchive}"
# 空值合法:无内置地址的构建由用户在首次启动的独立设置页填写,不注入占位地址。
api_base_url="${IOS_API_BASE_URL:-}"

# 版本断言默认以 ios/project.yml 为唯一事实来源;发布流程可显式覆盖。
project_version_script="$repo_root/scripts/ios-project-version.sh"
expected_marketing_version="${IOS_EXPECTED_MARKETING_VERSION:-$("$project_version_script" marketing)}"
expected_build_version="${IOS_EXPECTED_BUILD_VERSION:-$("$project_version_script" build)}"
if [[ -z "$expected_marketing_version" || -z "$expected_build_version" ]]; then
  echo "Unable to resolve expected iOS version values (IOS_EXPECTED_MARKETING_VERSION / IOS_EXPECTED_BUILD_VERSION)." >&2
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

if [[ -n "$api_base_url" ]]; then
  xcrun swiftc \
    "$repo_root/ios/BlackBox/App/AppConfiguration.swift" \
    "$repo_root/scripts/validate-ios-api-url.swift" \
    -o "$api_url_validator"
  if ! "$api_url_validator" "$api_base_url"; then
    echo "IOS_API_BASE_URL must satisfy the Prod AppConfiguration rules." >&2
    exit 1
  fi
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
  -skipPackagePluginValidation \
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
assert_plist_value CFBundleShortVersionString "$expected_marketing_version"
assert_plist_value CFBundleVersion "$expected_build_version"
assert_plist_value MinimumOSVersion 26.0
assert_plist_value API_BASE_URL "$api_base_url"
assert_plist_value ALLOW_INSECURE_LOCAL_API false

# 没有内置地址时,Info.plist 必须是真空串——不许出现 localhost 或其他占位地址,否则
# 首次启动不会进入服务器设置页。
if [[ -z "$api_base_url" ]]; then
  baked_in_api_url="$(read_plist_value API_BASE_URL || true)"
  if [[ -n "${baked_in_api_url//[[:space:]]/}" ]]; then
    echo "Archive without IOS_API_BASE_URL must keep API_BASE_URL empty, got '$baked_in_api_url'." >&2
    exit 1
  fi
fi

if /usr/libexec/PlistBuddy -c 'Print :NSAppTransportSecurity' "$info_plist" >/dev/null 2>&1; then
  echo "Prod archive must not contain NSAppTransportSecurity exceptions." >&2
  exit 1
fi

if [[ ! -f "$app_path/Assets.car" ]] ||
  [[ -z "$(find "$app_path" -maxdepth 1 -type f -name 'AppIcon*.png' -print -quit)" ]]; then
  echo "Compiled AppIcon was not found in the archive." >&2
  exit 1
fi

if [[ -e "$app_path/_CodeSignature" || -e "$app_path/embedded.mobileprovision" ]] ||
  codesign --verify "$app_path" >/dev/null 2>&1; then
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
echo "  version: ${expected_marketing_version} (${expected_build_version})"
if [[ -n "$api_base_url" ]]; then
  echo "  api:     $api_base_url"
else
  echo "  api:     (none baked in; first launch shows the server setup screen)"
fi
