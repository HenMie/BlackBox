#!/usr/bin/env bash
#
# 把无签名 Prod archive 打包成无签名 .ipa(Payload/<App>.app),并显式校验
# 产物结构与"确实未签名"这一事实。
#
# 本脚本不接触、不请求、不导入任何 Apple 签名身份、证书或 provisioning
# profile;它不会导出、重签或降级签名,只接受 archive-ios.sh 产出的无签名
# app,任何签名痕迹都会让打包失败。
#
# 用法:
#   ./scripts/package-ios-ipa.sh                    # 打包并校验
#   ./scripts/package-ios-ipa.sh --self-test        # 用合成 archive 校验打包与校验逻辑
#
# 环境变量:
#   IOS_ARCHIVE_PATH                 archive 路径,默认 build/ios/BlackBox.xcarchive
#   IOS_IPA_PATH                     IPA 输出路径,默认 build/ios/BlackBox.ipa
#   IOS_API_BASE_URL                 可选;提供时与 IPA 内 API_BASE_URL 精确比对(空值 = 无内置地址)
#   IOS_EXPECTED_MARKETING_VERSION   可选;默认采用 archive 内 CFBundleShortVersionString
#   IOS_EXPECTED_BUILD_VERSION       可选;默认采用 archive 内 CFBundleVersion
#
# 退出码 0 表示 IPA 已生成并通过全部校验;非 0 表示失败,且不产出可用 IPA。
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

bundle_id="com.henmie.blackbox"
minimum_os="26.0"
default_archive_path="build/ios/BlackBox.xcarchive"
default_ipa_path="build/ios/BlackBox.ipa"

# 由 require_archive_contract 填写的归档事实,供打包与校验使用。
archive_app_path=""
archive_app_name=""
app_executable=""
app_marketing_version=""
app_build_version=""
app_api_base_url=""

# 会话级临时目录:cleanup 在 EXIT 时读取,不能被函数局部作用域回收。
temp_root=""

cleanup_temp_root() {
  if [[ -n "$temp_root" ]]; then
    rm -rf "$temp_root"
  fi
}

trap cleanup_temp_root EXIT

note() {
  echo "$*"
}

fail() {
  echo "error: $*" >&2
  exit 1
}

resolve_path() {
  case "$1" in
  /*) printf '%s' "$1" ;;
  *) printf '%s/%s' "$repo_root" "$1" ;;
  esac
}

plist_value() {
  /usr/libexec/PlistBuddy -c "Print :$2" "$1" 2>/dev/null || true
}

has_plist_key() {
  /usr/libexec/PlistBuddy -c "Print :$2" "$1" >/dev/null 2>&1
}

require_plist_value() {
  local plist="$1" key="$2" expected="$3" label="$4"
  local actual
  actual="$(plist_value "$plist" "$key")"
  [[ "$actual" == "$expected" ]] ||
    fail "$label: $key must be '$expected', got '${actual:-<missing>}'"
}

# 无签名 = 没有 _CodeSignature、没有 provisioning profile、codesign 验签失败。
# 三个条件都必须是显式事实,不接受"看起来没有签名"。
assert_app_is_unsigned() {
  local app_path="$1" label="$2"
  if [[ -e "$app_path/_CodeSignature" ]]; then
    fail "$label contains a code signature directory: $app_path/_CodeSignature"
  fi
  if [[ -e "$app_path/embedded.mobileprovision" ]]; then
    fail "$label contains embedded.mobileprovision"
  fi
  if codesign --verify "$app_path" >/dev/null 2>&1; then
    fail "$label carries a valid code signature; only unsigned artifacts may be packaged"
  fi
}

find_app_bundle() {
  local archive_path="$1"
  local applications="$archive_path/Products/Applications"
  local bundles=() entry
  [[ -d "$applications" ]] || fail "archive has no Products/Applications: $applications"
  while IFS= read -r entry; do
    bundles+=("$entry")
  done < <(find "$applications" -maxdepth 1 -type d -name '*.app' -print)
  if [[ "${#bundles[@]}" -ne 1 ]]; then
    fail "archive must contain exactly one app bundle in Products/Applications, found ${#bundles[@]}"
  fi
  printf '%s' "${bundles[0]}"
}

# 校验归档 app 的结构、版本与配置契约,并记录打包需要的取值。
require_archive_contract() {
  local archive_path="$1"
  local plist marketing_version build_version api_url

  [[ -d "$archive_path" ]] || fail "archive not found: $archive_path"
  archive_app_path="$(find_app_bundle "$archive_path")"
  archive_app_name="$(basename "$archive_app_path")"
  plist="$archive_app_path/Info.plist"
  [[ -f "$plist" ]] || fail "archived app has no Info.plist: $plist"

  assert_app_is_unsigned "$archive_app_path" "archive app"

  require_plist_value "$plist" CFBundleIdentifier "$bundle_id" "archive app"
  require_plist_value "$plist" MinimumOSVersion "$minimum_os" "archive app"
  require_plist_value "$plist" ALLOW_INSECURE_LOCAL_API false "archive app"

  marketing_version="${IOS_EXPECTED_MARKETING_VERSION:-$(plist_value "$plist" CFBundleShortVersionString)}"
  build_version="${IOS_EXPECTED_BUILD_VERSION:-$(plist_value "$plist" CFBundleVersion)}"
  [[ -n "$marketing_version" ]] || fail "archive app has no CFBundleShortVersionString"
  [[ -n "$build_version" ]] || fail "archive app has no CFBundleVersion"
  require_plist_value "$plist" CFBundleShortVersionString "$marketing_version" "archive app"
  require_plist_value "$plist" CFBundleVersion "$build_version" "archive app"

  app_executable="$(plist_value "$plist" CFBundleExecutable)"
  [[ -n "$app_executable" ]] || fail "archive app has no CFBundleExecutable"
  [[ -x "$archive_app_path/$app_executable" ]] ||
    fail "archive app executable is missing or not executable: $archive_app_path/$app_executable"

  [[ -f "$archive_app_path/Assets.car" ]] || fail "archive app has no compiled Assets.car"
  if [[ -z "$(find "$archive_app_path" -maxdepth 1 -type f -name 'AppIcon*.png' -print -quit)" ]]; then
    fail "archive app has no compiled AppIcon*.png"
  fi

  api_url="$(plist_value "$plist" API_BASE_URL)"
  if [[ -n "$api_url" ]]; then
    case "$api_url" in
    https://*) ;;
    *) fail "archive app API_BASE_URL must be an absolute HTTPS URL, got '$api_url'" ;;
    esac
  fi
  if [[ -n "${IOS_API_BASE_URL:-}" && "$api_url" != "$IOS_API_BASE_URL" ]]; then
    fail "archive app API_BASE_URL ('$api_url') does not match IOS_API_BASE_URL ('$IOS_API_BASE_URL')"
  fi
  if has_plist_key "$plist" NSAppTransportSecurity; then
    fail "archive app must not contain NSAppTransportSecurity exceptions"
  fi

  app_marketing_version="$marketing_version"
  app_build_version="$build_version"
  app_api_base_url="$api_url"
}

# Payload/<App>.app 的 PKZip 打包:
# - Payload 必须是 zip 内唯一根目录(installer / 侧载工具按此结构查找 app)。
# - -y 保留符号链接(framework 的 Versions/Current 之类必须仍是链接),
#   -X 不写入扩展属性(否则 macOS 的 com.apple.provenance 会变成 ._* AppleDouble 条目)。
# 先把 app 复制到暂存区再打包,archive 本身不被修改。
package_into_ipa() {
  local app_path="$1" ipa_path="$2" stage_dir="$3"
  rm -rf "$stage_dir"
  mkdir -p "$stage_dir/Payload"
  ditto "$app_path" "$stage_dir/Payload/$(basename "$app_path")"
  (cd "$stage_dir" && zip -q -r -y -X "$ipa_path" Payload)
}

# 符号链接必须是链接且目标一致:被打包工具跟随并展开的 app 不是可用的 IPA。
list_symlinks() {
  local root="$1" entry
  (cd "$root" && find . -type l -print | LC_ALL=C sort | while IFS= read -r entry; do
    printf '%s -> %s\n' "$entry" "$(readlink "$entry")"
  done)
}

# 校验 IPA 结构、未签名状态,以及内部 app 与归档 app 的契约一致性。
verify_ipa() {
  local ipa_path="$1" extract_dir="$2"
  local entries root_entries unexpected extracted_app plist required

  [[ -f "$ipa_path" ]] || fail "IPA not found: $ipa_path"
  entries="$(unzip -Z1 "$ipa_path")"
  [[ -n "$entries" ]] || fail "IPA contains no entries: $ipa_path"

  if printf '%s\n' "$entries" | grep -Eq '(^/|(^|/)\.\.(/|$))'; then
    fail "IPA contains absolute or parent-relative entry paths"
  fi

  # IPA 根目录只能有 Payload/(不允许散落文件或 __MACOSX 资源叉目录)。
  root_entries="$(printf '%s\n' "$entries" | sed -E 's#^([^/]+).*#\1#' | LC_ALL=C sort -u)"
  unexpected="$(printf '%s\n' "$root_entries" | grep -vx 'Payload' || true)"
  if [[ -n "$unexpected" ]]; then
    fail "IPA root must contain only Payload/, found: $(printf '%s' "$unexpected" | tr '\n' ' ')"
  fi

  for required in "Payload/$archive_app_name/Info.plist" "Payload/$archive_app_name/$app_executable"; do
    if ! printf '%s\n' "$entries" | grep -Fxq "$required"; then
      fail "IPA is missing a required entry: $required"
    fi
  done

  if printf '%s\n' "$entries" | grep -Eq '(^|/)\._|(^|/)\.DS_Store$|(^|/)__MACOSX/'; then
    fail "IPA contains macOS metadata entries (AppleDouble ._* / .DS_Store / __MACOSX) that must not ship: $ipa_path"
  fi
  if printf '%s\n' "$entries" | grep -Eq '_CodeSignature/|(\.?mobileprovision$)|CodeResources$'; then
    fail "IPA contains signing artifacts that must not be shipped: $ipa_path"
  fi

  rm -rf "$extract_dir"
  mkdir -p "$extract_dir"
  ditto -x -k "$ipa_path" "$extract_dir"
  extracted_app="$extract_dir/Payload/$archive_app_name"
  [[ -d "$extracted_app" ]] || fail "IPA does not unpack to Payload/$archive_app_name"

  assert_app_is_unsigned "$extracted_app" "packaged IPA app"

  plist="$extracted_app/Info.plist"
  [[ -f "$plist" ]] || fail "packaged IPA app has no Info.plist"
  require_plist_value "$plist" CFBundleIdentifier "$bundle_id" "packaged IPA app"
  require_plist_value "$plist" CFBundleShortVersionString "$app_marketing_version" "packaged IPA app"
  require_plist_value "$plist" CFBundleVersion "$app_build_version" "packaged IPA app"
  require_plist_value "$plist" MinimumOSVersion "$minimum_os" "packaged IPA app"
  require_plist_value "$plist" ALLOW_INSECURE_LOCAL_API false "packaged IPA app"
  require_plist_value "$plist" API_BASE_URL "$app_api_base_url" "packaged IPA app"

  [[ -x "$extracted_app/$app_executable" ]] ||
    fail "packaged IPA app lost the executable bit: Payload/$archive_app_name/$app_executable"
  [[ -f "$extracted_app/Assets.car" ]] || fail "packaged IPA app has no compiled Assets.car"
  if [[ -z "$(find "$extracted_app" -maxdepth 1 -type f -name 'AppIcon*.png' -print -quit)" ]]; then
    fail "packaged IPA app has no compiled AppIcon*.png"
  fi

  local archive_symlinks extracted_symlinks
  archive_symlinks="$(list_symlinks "$archive_app_path")"
  extracted_symlinks="$(list_symlinks "$extracted_app")"
  if [[ "$archive_symlinks" != "$extracted_symlinks" ]]; then
    fail "packaged IPA app does not preserve the archive's symbolic links (links must be stored as links)"
  fi
}

write_checksum() {
  local ipa_path="$1" directory base
  directory="$(dirname "$ipa_path")"
  base="$(basename "$ipa_path")"
  (cd "$directory" && shasum -a 256 "$base" >"$base.sha256")
  printf '%s' "$directory/$base.sha256"
}

# ──────────────────────────────────────────────
# --self-test:用合成 archive 覆盖打包与校验的通过与拒绝路径(不需要 Xcode 工程)
# ──────────────────────────────────────────────
make_fake_archive() {
  local archive_path="$1" marketing_version="$2" build_version="$3" api_base_url="${4:-https://ipa-self-test.invalid}"
  local app_path="$archive_path/Products/Applications/BlackBox.app"
  mkdir -p "$app_path"
  printf '#!/bin/sh\nexit 0\n' >"$app_path/BlackBox"
  chmod +x "$app_path/BlackBox"
  printf 'fake compiled asset catalog\n' >"$app_path/Assets.car"
  printf 'fake compiled icon\n' >"$app_path/AppIcon60x60@2x.png"
  cat >"$app_path/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
	<key>CFBundleIdentifier</key>
	<string>com.henmie.blackbox</string>
	<key>CFBundleExecutable</key>
	<string>BlackBox</string>
	<key>CFBundleShortVersionString</key>
	<string>${marketing_version}</string>
	<key>CFBundleVersion</key>
	<string>${build_version}</string>
	<key>MinimumOSVersion</key>
	<string>26.0</string>
	<key>ALLOW_INSECURE_LOCAL_API</key>
	<false/>
	<key>API_BASE_URL</key>
	<string>${api_base_url}</string>
</dict>
</plist>
PLIST
}

expect_failure() {
  local description="$1"
  shift
  # 子 shell:被检查的断言通过 exit 1 拒绝,不能带走整个 self-test。
  if ("$@") >/dev/null 2>&1; then
    fail "self-test: expected a rejection but the check passed: $description"
  fi
  note "  ok (rejected): $description"
}

self_test() {
  temp_root="$(mktemp -d "${TMPDIR:-/tmp}/blackbox-ios-ipa-selftest.XXXXXX")"

  note "unsigned IPA packaging self-test"

  # 基线:合法无签名 archive 必须打包成功并通过全部校验。
  local archive="$temp_root/ok/BlackBox.xcarchive"
  local ipa="$temp_root/ok/BlackBox.ipa"
  local stage="$temp_root/ok/stage"
  local extract="$temp_root/ok/extract"
  make_fake_archive "$archive" "9.9.9" "42"
  IOS_EXPECTED_MARKETING_VERSION="9.9.9"
  IOS_EXPECTED_BUILD_VERSION="42"
  IOS_API_BASE_URL="https://ipa-self-test.invalid"
  require_archive_contract "$archive"
  package_into_ipa "$archive_app_path" "$ipa" "$stage"
  verify_ipa "$ipa" "$extract"
  local checksum_file
  checksum_file="$(write_checksum "$ipa")"
  (cd "$(dirname "$ipa")" && shasum -a 256 -c "$(basename "$checksum_file")" >/dev/null)
  note "  ok (accepted): unsigned archive packaged into structurally valid IPA"
  note "  ok (accepted): checksum file verifies: $(basename "$checksum_file")"

  # 无内置地址:API_BASE_URL 为空串时也要能打包(首次启动由用户填写服务器)。
  local no_api_archive="$temp_root/no-api/BlackBox.xcarchive"
  local no_api_ipa="$temp_root/no-api/BlackBox.ipa"
  make_fake_archive "$no_api_archive" "9.9.9" "42" ""
  IOS_API_BASE_URL=""
  require_archive_contract "$no_api_archive"
  package_into_ipa "$archive_app_path" "$no_api_ipa" "$temp_root/no-api/stage"
  verify_ipa "$no_api_ipa" "$temp_root/no-api/extract"
  note "  ok (accepted): archive without a baked-in API address packages cleanly"

  # 明文/非法内置地址仍然拒绝(空值才是合法"无地址"状态)。
  make_fake_archive "$temp_root/bad-api/BlackBox.xcarchive" "9.9.9" "42" "http://127.0.0.1:8080"
  IOS_API_BASE_URL=""
  expect_failure "archive app with a non-HTTPS API_BASE_URL" require_archive_contract "$temp_root/bad-api/BlackBox.xcarchive"
  IOS_API_BASE_URL="https://ipa-self-test.invalid"

  # 归档侧拒绝:签名目录 / provisioning profile / 有效(ad-hoc)签名。
  local rejected_archive="$temp_root/rejected/BlackBox.xcarchive"
  make_fake_archive "$rejected_archive" "9.9.9" "42"
  mkdir -p "$rejected_archive/Products/Applications/BlackBox.app/_CodeSignature"
  expect_failure "archive app with _CodeSignature" require_archive_contract "$rejected_archive"

  rejected_archive="$temp_root/rejected-provision/BlackBox.xcarchive"
  make_fake_archive "$rejected_archive" "9.9.9" "42"
  printf 'fake provisioning profile\n' \
    >"$rejected_archive/Products/Applications/BlackBox.app/embedded.mobileprovision"
  expect_failure "archive app with embedded.mobileprovision" require_archive_contract "$rejected_archive"

  local adhoc_archive="$temp_root/rejected-adhoc/BlackBox.xcarchive"
  make_fake_archive "$adhoc_archive" "9.9.9" "42"
  if codesign --force --sign - --timestamp=none \
    "$adhoc_archive/Products/Applications/BlackBox.app" >/dev/null 2>&1; then
    expect_failure "ad-hoc signed archive app (signature artifacts present)" \
      require_archive_contract "$adhoc_archive"
  else
    note "  ! skipped: ad-hoc signature case (codesign could not sign the synthetic bundle)"
  fi

  rejected_archive="$temp_root/rejected-version/BlackBox.xcarchive"
  make_fake_archive "$rejected_archive" "9.9.9" "42"
  IOS_EXPECTED_MARKETING_VERSION="1.2.3"
  expect_failure "archive app version mismatch" require_archive_contract "$rejected_archive"
  IOS_EXPECTED_MARKETING_VERSION="9.9.9"

  # 符号链接:归档里的链接必须在 IPA 里仍是链接(与真实 framework 结构同构)。
  local link_archive="$temp_root/links/BlackBox.xcarchive"
  make_fake_archive "$link_archive" "9.9.9" "42"
  local link_app="$link_archive/Products/Applications/BlackBox.app"
  mkdir -p "$link_app/Frameworks/F.framework/Versions/A"
  printf 'framework body\n' >"$link_app/Frameworks/F.framework/Versions/A/F"
  ln -s A "$link_app/Frameworks/F.framework/Versions/Current"
  require_archive_contract "$link_archive"
  package_into_ipa "$archive_app_path" "$temp_root/links/BlackBox.ipa" "$temp_root/links/stage"
  verify_ipa "$temp_root/links/BlackBox.ipa" "$temp_root/links/extract"
  note "  ok (accepted): symbolic links survive packaging"

  local deref_dir="$temp_root/deref"
  mkdir -p "$deref_dir"
  ditto -x -k "$temp_root/links/BlackBox.ipa" "$deref_dir"
  rm "$deref_dir/Payload/BlackBox.app/Frameworks/F.framework/Versions/Current"
  printf 'A\n' >"$deref_dir/Payload/BlackBox.app/Frameworks/F.framework/Versions/Current"
  (cd "$deref_dir" && zip -q -r -y -X "$temp_root/deref.ipa" Payload)
  expect_failure "IPA whose symbolic link was expanded into a regular file" \
    verify_ipa "$temp_root/deref.ipa" "$temp_root/deref-extract"

  # IPA 侧拒绝:Payload 内带签名目录、AppleDouble 元数据、根目录不是 Payload、缺少 Payload。
  local tamper_dir="$temp_root/tampered/payload"
  mkdir -p "$tamper_dir"
  ditto -x -k "$ipa" "$tamper_dir"
  mkdir -p "$tamper_dir/Payload/BlackBox.app/_CodeSignature"
  printf 'fake signature\n' >"$tamper_dir/Payload/BlackBox.app/_CodeSignature/CodeResources"
  (cd "$tamper_dir" && zip -q -r -y -X "$temp_root/tampered/BlackBox.ipa" Payload)
  expect_failure "IPA whose payload contains _CodeSignature" \
    verify_ipa "$temp_root/tampered/BlackBox.ipa" "$temp_root/tampered/extract"

  local metadata_dir="$temp_root/metadata"
  mkdir -p "$metadata_dir/Payload"
  ditto "$archive_app_path" "$metadata_dir/Payload/BlackBox.app"
  printf 'apple double\n' >"$metadata_dir/Payload/BlackBox.app/._BlackBox"
  (cd "$metadata_dir" && zip -q -r -y -X "$temp_root/metadata.ipa" Payload)
  expect_failure "IPA with AppleDouble ._* entries" \
    verify_ipa "$temp_root/metadata.ipa" "$temp_root/metadata-extract"

  local flat_dir="$temp_root/flat"
  mkdir -p "$flat_dir"
  ditto "$archive_app_path" "$flat_dir/BlackBox.app"
  (cd "$flat_dir" && zip -q -r -y -X "$temp_root/flat.ipa" BlackBox.app)
  expect_failure "zip without a Payload root" verify_ipa "$temp_root/flat.ipa" "$temp_root/flat-extract"

  local empty_dir="$temp_root/empty"
  mkdir -p "$empty_dir/Payload"
  (cd "$empty_dir" && zip -q -r -y -X "$temp_root/empty.ipa" Payload)
  expect_failure "IPA without the app bundle" verify_ipa "$temp_root/empty.ipa" "$temp_root/empty-extract"

  note "self-test passed"
}

main() {
  if [[ "${1:-}" == "--self-test" ]]; then
    [[ $# -eq 1 ]] || fail "unknown argument: $2"
    self_test
    return 0
  fi
  [[ $# -eq 0 ]] || fail "unknown argument: $1 (supported: --self-test)"

  local archive_path ipa_path checksum_file
  archive_path="$(resolve_path "${IOS_ARCHIVE_PATH:-$default_archive_path}")"
  ipa_path="$(resolve_path "${IOS_IPA_PATH:-$default_ipa_path}")"

  if [[ -e "$ipa_path" ]]; then
    echo "IPA output already exists: $ipa_path" >&2
    echo "Choose a new IOS_IPA_PATH or remove the existing output explicitly." >&2
    exit 1
  fi

  temp_root="$(mktemp -d "${TMPDIR:-/tmp}/blackbox-ios-ipa.XXXXXX")"

  note "Packaging unsigned IPA"
  note "  archive: $archive_path"
  note "  output:  $ipa_path"

  require_archive_contract "$archive_path"
  mkdir -p "$(dirname "$ipa_path")"
  package_into_ipa "$archive_app_path" "$ipa_path" "$temp_root/stage"
  verify_ipa "$ipa_path" "$temp_root/verify"
  checksum_file="$(write_checksum "$ipa_path")"

  note "Unsigned IPA gate passed"
  note "  app:      $archive_app_name ($bundle_id)"
  note "  version:  $app_marketing_version ($app_build_version)"
  note "  api:      $app_api_base_url"
  note "  signing:  unsigned (_CodeSignature / mobileprovision / codesign verify all absent)"
  note "  checksum: $checksum_file"
  note "  size:     $(wc -c <"$ipa_path" | tr -d ' ') bytes"
}

main "$@"
