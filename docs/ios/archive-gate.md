# iOS 0.5.0 无签名归档门禁

本门禁把 BlackBox iOS `0.5.0 (1)` 收敛为可在本机和 CI 重复验证的 device
archive。它不配置 Apple Developer Team，也不使用签名导出流程。

归档之后可以把它打包成**无签名 IPA**（`Payload/BlackBox.app` 结构）并作为 GitHub
Release asset 上传；签名与分发边界、GitHub 配置和产物校验契约见
[无签名 IPA 发布](./unsigned-ipa-release.md)。

## 入口

```sh
make ios-archive-gate \
  IOS_API_BASE_URL=https://api.example.com \
  IOS_ARCHIVE_PATH=build/ios/BlackBox.xcarchive
```

`IOS_API_BASE_URL` 可选：省略时不内置 API 地址，App 首次启动进入独立服务器设置页；
提供时必须是绝对 HTTPS 地址。`IOS_ARCHIVE_PATH` 可省略；如果目标已经存在，命令会
失败并保留原产物。

## 产物契约

| 项目 | 期望值 |
| --- | --- |
| Bundle ID | `com.henmie.blackbox` |
| Marketing version | `0.5.0` |
| Build | `1` |
| Minimum OS | `26.0` |
| Device family | iPhone + iPad |
| API URL | 未提供 `IOS_API_BASE_URL` 时为空；提供时与它完全一致 |
| ATS | Prod 无 `NSAppTransportSecurity` 豁免 |
| AppIcon | 1024x1024、无 alpha，并编译进 archive |
| Signing | 无 `_CodeSignature`、provisioning profile、identity 或 Team |

`AppIcon` 的几何规范、三套变体与落库流程见 `docs/ios/appicon.md`。

`Signing` 一项以 `_CodeSignature` / `embedded.mobileprovision` / `codesign --verify`
为准；归档元数据里的 `ApplicationProperties.SigningIdentity` / `Team` 在 Xcode 26
的 `CODE_SIGNING_ALLOWED=NO` 下会以**空串**存在，空值视为“无签名身份”，不判违规。

## 门禁组成

- `make check-ios-contract`：临时运行 Rust `dump-openapi`，以 JSON 结构比较
  Rust 文档、iOS vendored 快照和 Networking 包副本；同时检查生成器敏感 schema。
- `make test-ios`：运行 Networking 非集成测试，并在 iPhone 17 与 iPad Pro
  13-inch (M5) 上运行 app tests。
- `make archive-ios`：使用 Prod configuration 和
  `CODE_SIGNING_ALLOWED=NO` 归档，然后检查产物契约及指定警告。
- `make package-ios-ipa`（可选，归档之后）：把无签名 archive 打成
  `Payload/BlackBox.app` 结构的无签名 IPA 并写 `.sha256`，双向校验产物结构与
  “确实未签名”。不涉及任何签名身份、证书或 provisioning profile。

Rust 契约保证 `UserUpdate.display_settings` 可省略但出现时不可为 null；
`GET /api/v1/stickers/match` 命中时返回 `200 + StickerMatchResult`，未命中时
返回 `204`。这两项都有 Rust 单测和门禁结构断言。

## CI

GitHub Actions 的 iOS job 使用 `macos-26`，显式选择 Xcode 26.6，并下载
XcodeGen 2.46.0。发布 zip 的 SHA-256 固定为：

```text
4d9e34b62172d645eed6457cac13fc222569974098ef4ee9c3368bedf0196806
```

「匣 · 白文印章」AppIcon 三变体已落库，CI 现已完整执行：契约检查、无签名 IPA
打包自测（`./scripts/package-ios-ipa.sh --self-test`）、Dev 与 Prod 配置的
iPhone/iPad 模拟器单元测试，以及以保留域名 `https://archive.invalid` 注入配置的
无签名 Prod archive + 无签名 IPA 结构校验，并上传 7 天有效期的校验产物；
`https://archive.invalid` 只用于结构验证，不代表生产服务地址。仓库不保存真实生产地址。

归档/打包期望的版本默认取自 `ios/project.yml`（由
`scripts/ios-project-version.sh` 严格解析）；发布流程用 tag 推导值覆盖，tag 与
`project.yml` 不一致时发布直接失败。

## 明确排除

- Apple 签名、Provisioning Profile、TestFlight、App Store Connect 元数据
  （无签名 IPA 的打包与上传不属于此列，见
  [无签名 IPA 发布](./unsigned-ipa-release.md)）
- Privacy Manifest 与 App Store Connect 元数据
- 依赖真实后端、provider 和模型服务的 Networking integration tests
- APNs、动态图片和后续产品 backlog

这些事项应在门禁持续稳定后进入独立里程碑，不能通过放宽当前失败语义来混入。
