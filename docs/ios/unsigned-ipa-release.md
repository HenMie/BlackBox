# iOS 无签名 IPA 发布

推送 `v*` tag 时，`Release, Publish Docker & iOS IPA` workflow 在原有 Docker runtime 镜像
之外，构建并上传一个**无签名** iOS IPA 到该 tag 的 GitHub Release。本文是该产物
的入口契约、GitHub 配置、限制与校验方式。

本仓库不持有、也不请求任何 Apple 签名身份、证书或 provisioning profile。发布的
IPA **没有签名**，因此不能直接安装到非越狱设备——这是有意的边界，不是降级：流程
不允许用占位地址、跳过校验或静默改用签名导出来"把它弄通过"。

## 触发与 job

| job | runner | 作用 |
| --- | --- | --- |
| `release` | `ubuntu-latest` | 创建（或复用）GitHub Release，保留 `--generate-notes` |
| `docker` | `ubuntu-latest` | 原有的 `rust-runtime` / `web-runtime` 镜像矩阵，tag 语义不变 |
| `ios-ipa` | `macos-26` | 无签名 Prod archive → 无签名 IPA → 上传 Release asset |

`docker` 与 `ios-ipa` 都 `needs: release` 且互不依赖：IPA 失败不会阻止镜像发布，
反之亦然；哪一半失败在 Actions 里直接可见。tag 语义（`v*`、`-rc/-beta/-alpha`
预发布）保持不变。

## GitHub 配置

**唯一需要的 secrets 是 Docker Hub 的两个**，`ios-ipa` job 不读取任何 secret：

| 类型 | 名称 | 用途 |
| --- | --- | --- |
| Secret | `DOCKERHUB_USERNAME` | 镜像推送（既有） |
| Secret | `DOCKERHUB_TOKEN` | 镜像推送（既有） |
| Variable | `IOS_API_BASE_URL`（可选） | `ios-ipa`：提供时固化进 `Info.plist` 的公开 Prod API 地址；未提供则不内置地址 |
| Variable | `IOS_SOURCE_DOWNLOAD_PROXY_PREFIX`（可选） | `ios-source`：为软件源内 IPA 下载链添加自定义 HTTPS 反代前缀（留空则直连 GitHub Releases） |

`IOS_API_BASE_URL` 用 Repository variable（Settings → Secrets and variables →
Actions → **Variables**），不是 secret：它是写进产物的公开地址，不是凭据。它是
**可选**的：未配置时 `ios-ipa` job 打包“无内置地址”的 IPA，首次启动进入独立服务器
设置页由用户填写，不会回退到占位地址或 `localhost`；配置了但不是绝对 `https://`
URL 时，preflight 直接失败。仓库文件里不保存真实生产地址。

两个 job 都需要 `contents: write`（`release` 创建 Release，`ios-ipa` 上传 asset），
workflow 顶层仍是 `contents: read`。

## 产物

Release asset 命名为 `BlackBox-<tag 去掉 v>-unsigned.ipa`，并附
`.ipa.sha256`（同一目录下 `shasum -a 256 -c` 可直接校验）。上传后会重新下载
asset 并比对哈希，确认上传成功且内容一致。

`ios-ipa` 依次执行：

1. 固定 `macos-26` + `/Applications/Xcode_26.6.app`，下载 XcodeGen 2.46.0 并校验
   发布包 SHA-256。
2. preflight：tag 必须形如 `v<major>.<minor>.<patch>[-suffix]`，且与
   `ios/project.yml` 的 `MARKETING_VERSION` 一致；`IOS_API_BASE_URL` 可选，提供时
   必须是绝对 `https://`。
3. `make archive-ios`：Prod archive 使用 `CODE_SIGNING_ALLOWED=NO`，并按
   `docs/ios/archive-gate.md` 的契约校验产物（版本期望值由 tag 推导）。
4. `make package-ios-ipa`：把 `Products/Applications/BlackBox.app` 打成
   `Payload/BlackBox.app` 结构，校验后再写 sha256。
5. 上传 asset，回下载校验，并在 Release 正文追加一段可重复执行的无签名说明
   （`<!-- unsigned-ipa -->` 标记，重复运行不会重复追加；读取 Release 正文失败时该
   步骤直接失败，不会用空正文覆盖）。

## 无签名 IPA 的限制

- **不能直接安装**：非越狱设备必须用你自己的签名重新签一次（自签证书或免费
  Apple ID），例如 Xcode 的 Devices 窗口、Sideloadly、AltStore。
- 不含 `embedded.mobileprovision`，没有 App Store 收据、推送 entitlement 或
  Provisioning Profile；不是 TestFlight / App Store 包，不能提交 App Store Connect。
- 没有公证（notarization）。重签后的可用期取决于你自己的证书/描述文件（免费
  Apple ID 通常 7 天）。
- 它验证的是归档、打包与配置注入链路，**不能替代真实签名/TestFlight 验收**。
  Apple 签名、App Store 元数据、APNs 仍不在本阶段范围内。

## 本地复现

```sh
make archive-ios \
  IOS_API_BASE_URL=https://api.example.com \
  IOS_ARCHIVE_PATH=build/ios/BlackBox.xcarchive

make package-ios-ipa \
  IOS_ARCHIVE_PATH=build/ios/BlackBox.xcarchive \
  IOS_IPA_PATH=build/ios/BlackBox.ipa
```

两者都拒绝覆盖已存在的输出路径。可选变量：

| 变量 | 默认 | 说明 |
| --- | --- | --- |
| `IOS_EXPECTED_MARKETING_VERSION` | `ios/project.yml` | 发布流程传入 tag 推导值 |
| `IOS_EXPECTED_BUILD_VERSION` | `ios/project.yml` | 同上（tag 不携带 build 号） |
| `IOS_API_BASE_URL` | 空 | 可选；`package-ios-ipa` 提供时与 IPA 内取值精确比对，省略时要求 IPA 无内置地址 |

打包逻辑与校验规则可以不带 Xcode 工程验证（CI 也跑这一条）：

```sh
./scripts/package-ios-ipa.sh --self-test
```

self-test 用合成 archive 覆盖接受与拒绝两条路径：合法无签名归档被接受并产出结构
合法的 IPA；`_CodeSignature`、`embedded.mobileprovision`、ad-hoc 签名、版本不符、
Payload 内混入签名、AppleDouble `._*` 条目、符号链接被展开、缺少 `Payload` 根目录
都被拒绝。

## 产物校验契约

打包脚本对 archive 与生成的 IPA 双向断言：

| 检查 | 期望 |
| --- | --- |
| zip 根目录 | 仅 `Payload/`，无 `__MACOSX`、无 `._*`、无 `.DS_Store` |
| Payload 内容 | `Payload/BlackBox.app/` 含 `Info.plist`、`CFBundleExecutable`、`Assets.car`、`AppIcon*.png` |
| 签名 | 无 `_CodeSignature`、无 `embedded.mobileprovision`、`codesign --verify` 必须失败 |
| 符号链接 | 与 archive 内链接集合及目标逐一相同（不因打包被展开） |
| 权限位 | 可执行文件在 IPA 内仍是可执行 |
| 版本 | `CFBundleShortVersionString` / `CFBundleVersion` 与期望值一致 |
| 配置 | `API_BASE_URL` 为空或为绝对 HTTPS 并与注入值一致；`ALLOW_INSECURE_LOCAL_API=false`；无 `NSAppTransportSecurity` |
| Bundle ID | `com.henmie.blackbox` |

## 版本契约

`ios/project.yml` 的 `MARKETING_VERSION` / `CURRENT_PROJECT_VERSION` 是单一事实来源，
由 `scripts/ios-project-version.sh` 严格解析（取值必须唯一，否则非 0 退出）。发布时
tag 推导出的版本会覆盖归档期望值，因此 **tag 与 `project.yml` 不一致会直接失败**，
不会产出"名字是 v0.6.0、内容是 0.5.0"的产物。

## 手机端第三方软件源（GitHub Pages）

为方便直接在 iPhone 上拉取并自签名，仓库提供自动同步的第三方软件源工作流
`.github/workflows/ios-source.yml`（由 `scripts/build-ios-source.py` 生成）：

- **软件源 JSON 地址**：`https://henmie.github.io/BlackBox/appstore.json`
- **下载引导页**：`https://henmie.github.io/BlackBox/`
- **兼容工具**：同时输出平铺最新版本字段与嵌套 `versions[]` 历史版本数组，兼容**万能签**、
  **全能签**、**轻松签（ESign）**、**Feather**、**AltStore** 与 **SideStore**。
- **自动更新**：每次 `Release, Publish Docker & iOS IPA` 完成后自动重新扫描 GitHub
  Releases 中的无签名 IPA 并部署到 GitHub Pages；也支持在 Actions 中手动触发（可选收录
  prerelease）。
- **自定义加速反代（可选）**：如需为手机下载加速，可在仓库 Actions Variables 设置公开
  HTTPS 前缀 `IOS_SOURCE_DOWNLOAD_PROXY_PREFIX`（例如 `https://gh-mirror.example.com/`），
  重新运行 `Publish iOS Software Source (GitHub Pages)` 即可生效，无需修改代码。
