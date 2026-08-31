# BlackBox iOS

BlackBox 的原生 SwiftUI 客户端，最低系统为 iOS 26，当前应用版本为
`0.5.0 (1)`，Bundle ID 为 `com.henmie.blackbox`。当前发布工程目标是可重复
验证的无签名 Prod archive；Apple 签名、IPA 导出和 TestFlight 不在本阶段内。

## 环境要求

- macOS 26 与 Xcode 26.6
- XcodeGen 2.46.0
- Rust toolchain 与 `jq`，用于从 Rust 源码生成并校验 OpenAPI
- 首次解析 Swift Package 依赖时可访问对应 Git 仓库

`project.yml` 是 Xcode 工程唯一事实来源，生成的 `BlackBox.xcodeproj` 不入库。

## 配置模型

| 配置 | Info.plist | API 地址 | 网络策略 |
| --- | --- | --- | --- |
| Dev | `BlackBox/Info-Dev.plist` | `Configs/Dev.xcconfig` 中的 `http://127.0.0.1:8080` | 仅允许显式本地网络访问 |
| Prod | `BlackBox/Info-Prod.plist` | 归档时通过 `IOS_API_BASE_URL` 注入 | 仅接受绝对 HTTPS URL，不含 ATS 豁免 |

`AppConfiguration` 使用 `URLComponents` 解析 `API_BASE_URL`，拒绝未展开的构建
变量、嵌入凭据、query、fragment 和非法协议。HTTP 仅可在 Dev plist 明确允许
时用于 loopback 地址。配置错误会直接暴露，不会回退到 localhost。

iPhone 只声明竖屏；iPad 声明四个方向。两个配置都从构建设置读取
`0.5.0 (1)`，并面向 iPhone 与 iPad 通用设备族。

## 目录结构

```text
ios/
  project.yml
  Configs/
    Dev.xcconfig
    Prod.xcconfig
  Contracts/openapi.json
  BlackBox/
    App/AppConfiguration.swift
    Info-Dev.plist
    Info-Prod.plist
    Assets.xcassets/AppIcon.appiconset/
  BlackBoxTests/
  Packages/
    DesignSystem/
    Networking/
    Persistence/
```

`ios/Contracts/openapi.json` 是 iOS vendored 快照；Networking 的 build tool
plugin 受 SwiftPM 沙箱限制，因此包内还保留一份派生副本。Rust 生成快照、iOS
快照和包内副本必须结构化一致。

## 本地开发

```sh
make ios-generate

cd ios
xcodebuild -project BlackBox.xcodeproj \
  -scheme BlackBox-Dev \
  -destination 'platform=iOS Simulator,name=iPhone 17,OS=latest' \
  build
```

Dev scheme 默认连接本机 `127.0.0.1:8080`。启动完整 Rust 后端使用仓库根目录的
`make dev`。

## 无签名归档门禁

```sh
make ios-archive-gate \
  IOS_API_BASE_URL=https://api.example.com \
  IOS_ARCHIVE_PATH=build/ios/BlackBox.xcarchive
```

`IOS_API_BASE_URL` 必填。`IOS_ARCHIVE_PATH` 可省略，默认值如上；路径已存在时
命令会明确失败，不会自动删除。归档使用 `CODE_SIGNING_ALLOWED=NO`。

门禁依次执行：

1. 从 Rust 源码临时生成 OpenAPI，并用 `jq` 与三份快照做结构化比较。
2. 验证 `UserUpdate.display_settings` 的非空可选语义，以及贴纸匹配接口的
   `200`/`204` 响应契约。
3. 运行 Networking 的全部非集成测试。
4. 在 iPhone 17 和 iPad Pro 13-inch (M5) 模拟器运行 app 单测。
5. 构建 Prod device archive，校验 Bundle ID、版本、最低系统、API 地址、ATS、
   AppIcon、签名身份和 Team。
6. 拒绝 OpenAPI `null` schema 与方向声明警告。

单独命令为：

```sh
make check-ios-contract
make test-ios
make archive-ios IOS_API_BASE_URL=https://api.example.com
```

CI 固定 Xcode 26.6 和 XcodeGen 2.46.0，并校验 XcodeGen 发布包的 SHA-256。
当前 AppIcon 尚未提交，因此 CI 只运行契约检查和 iPhone/iPad 测试；图标落库
后再启用完整 archive job，并使用保留域名 `https://archive.invalid` 验证配置
注入。仓库不保存真实生产地址，也不会用占位图绕过归档门禁。

## 契约同步

后端契约发生变化时，先从 Rust 源生成，再同步两份 iOS 快照：

```sh
cargo run --manifest-path rust/Cargo.toml \
  -p blackbox-api-shell --bin dump-openapi -- \
  docs/backend-rust/openapi-mvp.json
cp docs/backend-rust/openapi-mvp.json ios/Contracts/openapi.json
ios/Packages/Networking/scripts/sync-openapi.sh
make check-ios-contract
```

不要手工修改任一 iOS OpenAPI 副本来绕过生成器问题。生成器不支持的 schema
必须从 Rust utoipa 声明处修复。

## 测试边界

`make test-ios` 明确排除 `IntegrationTests` 和 `Phase3IntegrationTests`，因为它们
需要真实 Rust 后端、有效 provider 配置和模型服务。它们是手动验证通道，不能
依靠 `XCTSkip` 作为 CI 成功证据。需要验证时运行：

```sh
cd ios/Packages/Networking
BLACKBOX_TEST_BASE_URL=http://127.0.0.1:8080 swift test \
  --filter IntegrationTests
BLACKBOX_TEST_BASE_URL=http://127.0.0.1:8080 swift test \
  --filter Phase3IntegrationTests
```

`--filter IntegrationTests` 同时覆盖 `SessionRevocationIntegrationTests`
（login → refresh → logout、logout-all 多设备吊销、refresh 重放吊销整个
session family），只需可达的 Rust 后端，不依赖模型服务。其中 admin 禁用
真链路（`testAdminDisableRevokesSession`）还需要 `BLACKBOX_TEST_ADMIN_EMAIL` /
`BLACKBOX_TEST_ADMIN_PASSWORD`（`make bootstrap-admin` 创建的 dev 管理员），
未配置时该用例单独 graceful skip。

```sh
cd ios/Packages/Networking
BLACKBOX_TEST_BASE_URL=http://127.0.0.1:8080 \
BLACKBOX_TEST_ADMIN_EMAIL=... BLACKBOX_TEST_ADMIN_PASSWORD=... \
  swift test --filter SessionRevocationIntegrationTests
```

Networking 的 token 生命周期、401 串行刷新、幂等写入与 SSE 重连由确定性单测
覆盖；app target 的状态机、格式化和配置解析由 `BlackBoxTests` 覆盖。

## 下一阶段

以下内容不属于 `0.5.0` 无签名归档门禁：

- Apple Developer Team、证书、Provisioning Profile、IPA 与 TestFlight
- Privacy Manifest 与 App Store 元数据
- APNs、动态图片、服务端 token 吊销
- 日记/Hindsight 强化、空态插画与贴纸推荐 UI

签名接入前应先保持本门禁稳定通过，再单独增加签名与分发验证。
