# BlackBox

BlackBox 的生产后端是 Rust workspace，客户端契约面为 `/api/v1`。本仓库
仍保留 `frontend/` 源码供独立演进，但它不属于部署拓扑。后端运行、迁移、
队列和定时任务不依赖任何 Python 或 Node.js 文件。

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
cd rust && cargo fmt --all -- --check
cd rust && cargo clippy --workspace --all-targets --all-features -- -D warnings
cd rust && cargo test --workspace
```

前端源码与前端测试不属于本次 Rust-only 后端重构范围。
