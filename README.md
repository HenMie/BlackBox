# BlackBox

BlackBox 的生产后端是 Rust workspace，客户端契约面为 `/api/v1`。本仓库
同时维护面向终端用户的 SwiftUI iOS 客户端（完整承载全部用户功能）和仅面向
系统管理员的 Next.js Web 管理后台。后端运行、迁移、队列和定时任务不依赖任何
Python 或 Node.js 文件。

## 后端运行单元

- `blackbox-api`：认证、聊天、记忆、媒体、社交、日记、日历、贴纸、备份恢复和管理 API。
- `blackbox-worker`：export、backup、restore、maintenance、moments、diary 队列任务。
- `blackbox-scheduler`：周期任务调度和 Redis 租约去重。
- `blackbox-migrate`：一次性 SQLx migration runner，必须先于其他 Rust 服务执行。
- PostgreSQL、Redis、Hindsight：外部基础设施；服务器 `STORAGE_PATH` 持久卷保存 artifact。

## 快速启动

```sh
cp .env.example .env
make dev-setup
make dev-migrate
make dev
make bootstrap-admin ADMIN_EMAIL=admin@example.com ADMIN_PASSWORD='use-a-real-secret'
```

`make dev` 启动 PostgreSQL、Redis、Hindsight、Rust API、worker 和 scheduler。
生产部署使用 `docker-compose.yml` 的 Rust-only 服务拓扑，不包含 Web 前端。

## 客户端

- `frontend/`：Next.js 16 **管理员后台**（仅限 `admin` 角色登录，负责系统概览、
  用户管理、模型供应商与目录、默认任务模型、系统设置、错误日志与审计日志；终端用户
  完全不使用网页端）。单元测试由 Vitest 执行，管理端浏览器流程在 `e2e/` 中由 Playwright 执行。
- `ios/`：iOS 26+ SwiftUI 客户端（显示名「黑匣子」），完整承载 100% 终端用户功能
  （登录/注册/改密、多身份与个人资料、对话与思考过程、聊天记录导入、伙伴与记忆、
  日记与动态、日历纪念日、表达模板、表情贴纸、用量统计、云端备份/恢复与本机归档导入）。
  Xcode 工程由 XcodeGen 2.46.0 根据 `ios/project.yml` 生成，应用版本为 `0.5.0 (1)`，
  Bundle ID 为 `com.henmie.blackbox`。

iOS 无签名归档门禁会校验 OpenAPI、在 iPhone 和 iPad 模拟器运行测试，并验证
Prod archive 的配置、图标、网络策略和无签名状态；归档后可继续打包无签名 IPA：

```sh
make ios-archive-gate \
  IOS_API_BASE_URL=https://api.example.com \
  IOS_ARCHIVE_PATH=build/ios/BlackBox.xcarchive

make package-ios-ipa \
  IOS_ARCHIVE_PATH=build/ios/BlackBox.xcarchive \
  IOS_IPA_PATH=build/ios/BlackBox.ipa
```

Prod 的 `IOS_API_BASE_URL` 可选：留空时不内置地址，App 首次启动进入独立服务器
设置页；提供时只接受绝对 HTTPS URL。门禁与打包不会覆盖已有产物；需要重新归档或
打包时应显式选择新路径或自行处理旧产物。详见
[`ios/README.md`](ios/README.md)、
[`docs/ios/archive-gate.md`](docs/ios/archive-gate.md) 和
[`docs/ios/unsigned-ipa-release.md`](docs/ios/unsigned-ipa-release.md)。

## API 约定

错误响应统一包含 `code`、`message`、`request_id`、`retryable` 和可选
`field_errors`。列表接口使用稳定排序的 cursor 分页。可重试写操作使用
`Idempotency-Key`，请求 hash 和原始响应由 PostgreSQL 保存。聊天 run 返回
SSE protocol version 1，事件带单调 `event_id`、heartbeat 和明确终态。

媒体、生成图、备份、导出、导入和恢复文件使用逻辑 `storage_key`；业务代码
不拼接绝对路径。写入经过临时文件、checksum、`fsync`、不可覆盖提交和原子
rename，读取按用户权限校验。

## 验证

```sh
make test
make check-ios-contract
make test-ios
make test-ios-prod
```

Rust 的独立格式、lint 和测试命令仍可通过 `make fmt`、`make clippy` 和
`make test-backend` 执行。
