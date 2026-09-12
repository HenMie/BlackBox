# BlackBox iOS

BlackBox 的原生 SwiftUI 客户端，最低系统为 iOS 26，当前应用版本为
`0.5.0 (1)`，Bundle ID 为 `com.henmie.blackbox`。当前发布工程目标是可重复验证的
**无签名** Prod archive 与由它打包的无签名 IPA；Apple 签名、签名导出、TestFlight
与 App Store 分发不在本阶段内。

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
| Prod | `BlackBox/Info-Prod.plist` | 归档时通过可选的 `IOS_API_BASE_URL` 注入；未设置则留空 | 仅接受绝对 HTTPS URL，不含 ATS 豁免 |

`AppConfiguration` 使用 `URLComponents` 解析 `API_BASE_URL`，拒绝未展开的构建
变量、嵌入凭据、query、fragment 和非法协议。HTTP 仅可在 Dev plist 明确允许
时用于 loopback 地址。配置错误会直接暴露，不会回退到 localhost。

iPhone 只声明竖屏；iPad 声明四个方向。两个配置都从构建设置读取
`0.5.0 (1)`，并面向 iPhone 与 iPad 通用设备族。

## 真机联调（自定义服务器地址）

Dev 构建（`DEBUG`）的登录页底部有「服务器：…」入口，可输入自定义 API
地址，保存后立即生效（重建 App 级状态），「恢复默认」回到 Info.plist 注入值。
校验规则：https 任意地址；http 仅限回环 / 私网（局域网 IP、Tailscale
CGNAT 段 100.64.0.0/10、`.local`）。Prod 构建首次启动也会先显示独立的服务器设置页，
之后可在「设置 › 服务器」中修改。

两种典型用法：

- **Tailscale**：Mac 上 `tailscale serve --bg 8080`，app 里填
  `https://<mac>.<tailnet>.ts.net`（有效证书，后端无需改监听地址）。
- **局域网直连**：后端以 `RUST_API_BIND_ADDR=0.0.0.0:8080` 启动，app 里填
  `http://<Mac 局域网 IP>:8080`（同一 Wi-Fi）。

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
    Assets.xcassets/AppIcon.appiconset/   # 见 docs/ios/appicon.md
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

## 模拟器界面验收

`BlackBox-UIAcceptance` 是独立的手动验收 scheme，不加入默认 `make test-ios`。
先准备允许测试账号注册、配置了真实模型的隔离 Rust 服务，再运行：

```sh
xcodebuild -project ios/BlackBox.xcodeproj -scheme BlackBox-UIAcceptance \
  BLACKBOX_TEST_BASE_URL=http://127.0.0.1:18080 \
  -destination 'platform=iOS Simulator,name=iPhone 17,OS=latest' \
  -destination 'platform=iOS Simulator,name=iPad Pro 13-inch (M5),OS=latest' \
  -test-timeouts-enabled YES -default-test-execution-time-allowance 240 \
  -maximum-test-execution-time-allowance 240 test
```

240s 用于连续的真实生成、前后台恢复、重新启动、外观切换和无障碍审计；
每次等待有独立期限。测试截图保存在 xcresult 附件中。Networking 手动集成
用例还会等待真实 Hindsight operation 完成（最多 120s），不以已提交代替完成。

日记/动态页面的 `SocialAcceptanceTests` 还需要启动隔离夹具服务。只指定专用测试数据库与 API，切勿指向业务库：

```sh
BLACKBOX_TEST_BASE_URL=http://127.0.0.1:18080 \
BLACKBOX_SOCIAL_TEST_POSTGRES_CONTAINER=your-isolated-postgres \
BLACKBOX_SOCIAL_TEST_POSTGRES_DATABASE=your_test_database \
BLACKBOX_SOCIAL_TEST_POSTGRES_USER=your_test_user \
node scripts/social-ui-fixtures.cjs
```

服务绑定本机 18082；每次测试注册独立账号、写入明确的阅读夹具，并用单独转发地址隔离 Keychain。App 请求仍转发到真实 Rust API。测试 teardown 或夹具服务正常退出会删除自己创建的账号；进程强制中断后应核对并清理 `ui-social-` 测试账号。该页面测试不调用真实模型，不能替代生成/记忆链路验收。可在上述 xcodebuild 命令中添加 `-only-testing:BlackBoxUIAcceptanceTests/SocialAcceptanceTests` 单独执行。

页面验收先通过登录 UI 建立真实会话，再重启 App 检查持久登录并开始页面流程，避免系统密码建议弹层的跨进程点击时序干扰。`testMonthSelectionAndReversibleLongMoment` 验证长文展开/收起的实际高度变化和月份选择；`testSocialLight` / `testSocialDarkLarge` 收集逐页可访问性报告，发现问题仍使测试失败。不要把功能用例通过当作可访问性审计通过。

`testAutomationSaveAndDiscardAcrossRestart` 验证自动开关、概率模式保存、重启重读和放弃修改；`testTaskModelsPersistEffectiveSelection` 分别保存日记/动态模型，并通过真实 GET 接口核对有效预设与参数。配置测试使用独立命名的测试预设，不含可用供应商凭据、不执行生成；teardown 和服务正常退出同时清理该预设。两项多页面重启用例使用 120s 单项时限。

`testTaskModelValidationIsVisibleAndKeepsInput` 输入超出模型上限的数值，检查错误可见、键盘收起、输入保留且服务端配置未变。该用例可单独使用 60s 时限。系统开关需点击其内部 Switch；替换数字需先选中原值；保存结果需等待编辑弹窗消失，不能依据其下方仍存在的导航栏推断保存完成。

`testMomentAndReplyRecoverAcrossNavigationAndRestart` 和 `testDiaryRecoversAndReopensSameResult` 还需要真实 `moments`、`diary` worker，使用与隔离 API 相同的 `DATABASE_URL`、`REDIS_URL`、`SECRET_KEY`、`ENCRYPTION_KEY`；夹具服务也须传入该 `ENCRYPTION_KEY`。分别以 `BLACKBOX_WORKER_KIND=moments` / `diary` 启动 `rust/target/debug/blackbox-worker`，可将 `RUST_MOMENTS_DIARY_WORKER_INTERVAL_MS` 设为 `1000`。这些进程必须全部指向专用测试基础设施。

生命周期夹具通过 `social-ui-provider.cjs` 提供明确的测试 SSE 上游：收到真实请求后暂停终止帧，由 UI 测试在离页、后台和重启检查后主动释放。测试核对原任务 ID、结果引用、评论归因、调用/用量次数及后台停止轮询，不直接改写任务状态。使用 240s 单项时限和 `-maximum-concurrent-test-simulator-destinations 1`，避免被暂停的同类任务互相阻塞。此证据验证真实 API/worker 的原生恢复流程，不是外部模型内容或 Hindsight 同步验收；后者见后端真实链路记录。

`testLostResponsesAndOfflineRecoveryReuseOriginalWrites` 使用相同生命周期环境，覆盖生成/评论响应丢失后的重启重试，以及任务观察断网后恢复。夹具 `drop-writes` 模式在真实 API 完整返回后断开客户端连接，`offline` 模式直接断开应用连接；均由测试明确开启并恢复，不修改生产网络行为。附件记录实际上游 HTTP 状态、幂等键、任务/评论/用量数量及被阻断请求数。

`testAccountSwitchIsolatesDraftsAndRunningTasks` 使用两个真实测试账号验证退出/重新登录时任务和评论草稿归属；`testServerSwitchKeepsSameAccountDraftsSeparate` 使用服务器地址表单切换两个独立转发地址，验证同账号不同服务器的 SwiftData 缓存隔离。两者都通过真实 UI 和 API，不以 `launchArguments` 直接改地址来代替服务器表单操作。结果和限制见执行记录。

`testAccountSwitchDuringReplyKeepsOriginalAttribution` 在甲账号的评论回复执行中登录乙账号，在乙账号使用期间释放上游响应，再登录甲账号；核对乙看不到甲的评论/回复，甲恢复原任务及单条回复，评论身份和本地用量不重复。此连续三次登录用例使用 240s 时限；夹具状态查询同时支持预置动态与任务生成的动态。

`testMainPagesRemainReachableAcrossRotation` 验证十个主要页面的横竖屏关键操作与水平边界。横屏滑动必须针对实际 CollectionView/ScrollView，避免 Application 级手势丢失旋转后的坐标空间；该多页面用例使用 240s 时限。

`testThousandMomentScrollPerformanceAndInteraction` 用明确的 `longList=1` 夹具创建 1000 条动态，测量三轮滚动的时钟、CPU 和内存数据，再验证真实游标分页和评论草稿输入。它使用 240s 时限，指标作为模拟器基线，不代表真机帧率或预设性能阈值。

`testInvalidServerConfigurationIsVisibleWithoutFallback` 验证无效配置显示错误页；`testUnreachableServerAtColdStartRecoversAccountAndDraft` 验证已有会话在服务器不可达时显示重试入口，恢复后保留账号和草稿。`testFailedPreparationRetriesSameTaskAndUncertainDoesNotRetry` 验证模型准备失败可重试、provider 已开始但结果未知时不可自动重试。失败详情使用稳定中文文案，不展示 provider 原始错误体或内部错误码。

`CharacterAutomationTests` 在 `BlackBox-Dev` scheme 下运行，覆盖定时、概率、随机时间段及模板绑定的规则编码和错误恢复。它们验证状态层契约；原生逐字段 UI 仍需按计划补充。

`testAutomationSaveAndDiscardAcrossRestart` 还会在原生表单中依次显示三种发布方式，并滚动到开始/结束时间等字段后再保存；字段定位按实际 SwiftUI 可访问性结构执行。

该用例以 `templates=1` 启动夹具时，还会分别选择日记与动态模板并通过服务端返回的模板 ID 验证绑定；Picker 选择后需按系统导航返回设置页再保存。

## 无签名归档与 IPA 门禁

```sh
make ios-archive-gate \
  IOS_API_BASE_URL=https://api.example.com \
  IOS_ARCHIVE_PATH=build/ios/BlackBox.xcarchive
```

`IOS_API_BASE_URL` 可选：省略时归档不内置 API 地址，App 首次启动进入独立服务器
设置页；提供时必须是绝对 HTTPS 地址。`IOS_ARCHIVE_PATH` 可省略，默认值如上；
路径已存在时命令会明确失败，不会自动删除。归档使用 `CODE_SIGNING_ALLOWED=NO`。

归档后可以打成无签名 IPA（`Payload/BlackBox.app` 结构 + `.sha256`）：

```sh
make package-ios-ipa \
  IOS_ARCHIVE_PATH=build/ios/BlackBox.xcarchive \
  IOS_IPA_PATH=build/ios/BlackBox.ipa
```

打包脚本不看“看起来像未签名”，而是双向断言：无 `_CodeSignature`、无
`embedded.mobileprovision`、`codesign --verify` 必须失败，并校验 `Payload` 结构、
符号链接未被展开、可执行位、Bundle ID、版本、API 地址与 ATS。推送 `v*` tag 时
`.github/workflows/release.yml` 的 `ios-ipa` job 会构建并把该 IPA 上传为 GitHub
Release asset（除既有 Docker Hub 两个 secret 外不需要其他 secret；Prod API 地址来自
可选的 Repository **variable** `IOS_API_BASE_URL`，未设置时打包不内置地址的 IPA，
首次启动进入独立服务器设置页）。

**无签名 IPA 不能直接安装**：非越狱设备必须用你自己的证书重新签名。完整限制、
GitHub 配置与产物契约见 [无签名 IPA 发布](../docs/ios/unsigned-ipa-release.md)。

打包逻辑可以离线自测（CI 也跑这一条）：

```sh
./scripts/package-ios-ipa.sh --self-test
```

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
make package-ios-ipa
```

归档与打包期望的版本默认取自 `ios/project.yml`（`scripts/ios-project-version.sh`）；
发布流程用 tag 推导值覆盖，tag 与 `project.yml` 不一致时发布会直接失败。

CI 固定 Xcode 26.6 和 XcodeGen 2.46.0，并校验 XcodeGen 发布包的 SHA-256。
AppIcon 资产集（`Assets.xcassets/AppIcon.appiconset/`，1024x1024、无 alpha）是归档
的硬性前提，缺失时归档脚本会直接失败，不会用占位图降级。

AppIcon 的几何规范、三套变体（default / dark / tinted）、提示词、生图落库工具
（`scripts/ios-appicon.py`）与验收清单见 `docs/ios/appicon.md`。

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

## 聊天增量输出与本地数据升级

服务端使用真正的 provider SSE 增量正文；iOS 收到正文即显示，取消人为分段揭示动画。错误、断线和取消均保留已收到的正文。只有包含明确终态的 `done` 才表示 run 已提交；同键恢复按事件 ID 去重。

待恢复记录同时保存正文和事件序号，每 100ms 合并一次本地快照，前后台切换、失败和完成时同步保存最新值。服务器 journal 是最终依据。历史缓存保留状态、媒体 parts 和 metadata，未知用量显示为未知。

认证 token 按服务器地址隔离，SwiftData 与备份恢复记录按服务器及账号隔离。旧版无服务器归属的 Keychain token 和 SwiftData 数据不自动分配给新服务器；升级后需重新登录，服务器历史会重新同步。旧库保留；其中尚未确认归属的待发送请求不会自动重发。若旧请求尚未出现在服务器历史，仍需人工核对旧库后恢复，不能视为已经自动迁移完成。

详细实现与验证边界见 [审校报告](../docs/audits/ios-review-2026-09-06.md) 和 [流式契约](../docs/backend-rust/chat-streaming-v1.md)。

## 下一阶段

以下内容不属于当前无签名归档 / IPA 门禁：

- Apple Developer Team、证书、Provisioning Profile、签名导出、TestFlight
- Privacy Manifest 与 App Store Connect 元数据
- APNs、动态图片、服务端 token 吊销
- 日记/Hindsight 强化、空态插画与贴纸推荐 UI

签名接入前应先保持本门禁稳定通过；届时再单独增加签名与分发验证，不能通过放宽
当前失败语义混入。
