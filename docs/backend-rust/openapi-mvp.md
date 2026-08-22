# BlackBox Rust 后端 MVP OpenAPI 契约手册（iOS 客户端）

本文档与 `docs/backend-rust/openapi-mvp.json` 配套使用。JSON 由
`cargo run -p blackbox-api-shell --bin dump-openapi`（可带一个输出路径参数）
从代码注解生成，覆盖 MVP 端点；本文档补充 OpenAPI 表达不了的流式协议、
重连语义与客户端约束。**字段名、事件名以代码为准**，本手册已与
`rust/crates/api-shell/src/public_api/` 及 `rust/fixtures/` 交叉核对。

## 1. 基本信息

- Base path：`/api/v1`
- 认证：除 `POST /auth/register`、`POST /auth/login`、`POST /auth/refresh`、
  `POST /auth/logout`、`GET /auth/register-status` 外，所有端点要求
  `Authorization: Bearer <access_token>`（OpenAPI security scheme：`bearer_auth`）。
- 时间戳字段：RFC 3339 / ISO 8601 UTC 字符串；ID 字段：UUID 字符串。

## 2. 统一错误体

所有 4xx/5xx 返回同一个 JSON 结构（schema：`ErrorBody`），并附带
`X-Request-Id` 响应头（与 `request_id` 字段相同）：

```json
{
  "code": "bad_request",
  "message": "Invalid pagination cursor",
  "request_id": "uuid",
  "retryable": false,
  "detail": "Invalid pagination cursor",
  "field_errors": null
}
```

- `code` 取值与 HTTP 状态对应：`bad_request`(400)、`unauthorized`(401)、
  `forbidden`(403)、`not_found`(404)、`conflict`(409)、
  `validation_error`(422)、`service_unavailable`(5xx 可重试)、其余 `request_error`。
- `retryable`：5xx 与 429/503 为 `true`。
- `message` 与 `detail` 当前内容相同。
- `field_errors` 可选，仅在部分校验场景出现。

## 3. 认证与 Token 生命周期

- `POST /auth/register`（201）与 `POST /auth/login`（200）返回
  `TokenResponse { access_token, refresh_token, token_type: "bearer" }`。
- `POST /auth/refresh`：**refresh token 一次性使用，零重放窗口**。服务端以
  jti 为键在 Redis 做 `SET NX` 登记，任何 refresh token 第二次使用直接返回
  401（`Token has been revoked`）。**客户端必须串行化刷新**：同一时刻只允许
  一个 refresh 请求在飞，拿到新 token 对后原子替换本地存储；并发刷新会导致
  后到的请求 401 并可能被误判为 token 被盗。
- access token 过期后一律走 refresh，401 `unauthorized` 即触发刷新流程。
- `POST /auth/logout`（204）：登出并吊销 refresh token。请求体与 refresh 相同
  （`{ "refresh_token": "..." }`），不需要 access token。服务端校验签名 / exp /
  token 类型后，把该 jti 写入与 refresh 相同的 `used_rt:{jti}` Redis 标记
  （`SET EX <refresh_ttl>`，幂等，可重复调用）。此后该 refresh token 再调
  `/auth/refresh` 一律 401。token 无效或过期返回 401；Redis 不可用返回 503。
  客户端在拿到 204 或 401 后都应丢弃本地 token 对。

## 4. Cursor 分页

适用于 `GET /conversations`、`GET /conversations/{id}/messages`
（以及 `GET /media`，未纳入 MVP JSON 但行为一致）。

- 请求参数：`?cursor=<opaque string>&limit=<1..100>`。
- `limit` 省略默认 50；为 0 或超过 100 返回 400。
- 响应：`{ items|messages, next_cursor, has_more }`。`has_more=false` 时
  `next_cursor` 为 `null`，分页结束。
- cursor 是不透明字符串（base64url 编码的 `{timestamp, id}`），客户端不得解析。
- **cursor 非法（无法解码、前后有空白等）返回 400 `Invalid pagination cursor`**，
  客户端应丢弃该 cursor 并从头拉取。
- 排序：会话列表按 `updated_at desc`；消息列表按 `created_at asc`。

## 5. 幂等（Idempotency-Key）

以下 MVP 端点**强制** `Idempotency-Key` 请求头：

- `POST /conversations`（operation：`conversation.create`）
- `POST /conversations/{id}/runs`（operation：`conversation.run:{conversation_id}`）
- `POST /media/upload`（operation：`media.upload`）

规则：

- key 要求 ASCII、1–255 字符、首尾无空白；缺失或不合法返回 400。
- 同一用户 + 同一 operation + 同一 key：
  - 请求体不同 → 409 `Idempotency-Key was already used with a different request`；
  - 首个请求仍在处理 → 409 `The idempotent request is still in progress`；
  - 已完成 → 原样重放存储的状态码与响应体（runs 端点重放整段 SSE 帧文本）。
- **记录 24 小时后过期**（数据库 `expires_at = now() + 24h`，下次同 key 请求时惰性
  清理）。客户端生成 UUID v4 即可，重试时复用同一个 key。

## 6. SSE 聊天流：`POST /api/v1/conversations/{id}/runs`

请求体 `RunCreateRequest`：

```json
{
  "parent_id": "uuid|null（可省略）",
  "user_message_id": "uuid（客户端预生成）",
  "assistant_message_id": "uuid（客户端预生成）",
  "parts": [ { "type": "text", "text": "..." } ],
  "model_preset_id": "uuid|null（可省略）",
  "prompt_template_id": "uuid|null（可省略）"
}
```

### 6.1 响应与帧格式

- 状态码 200，`Content-Type: text/event-stream; charset=utf-8`，
  `Cache-Control: no-cache, no-transform`，`X-Accel-Buffering: no`，
  `X-Blackbox-Stream-Protocol: 1`。
- 帧为标准 SSE 三行格式，帧间空行分隔：

```
id: <seq>
event: <event_name>
data: <单行 JSON>
```

- `data` 的 JSON 信封固定为：

```json
{
  "protocol_version": 1,
  "event_id": <从 1 递增的整数，与 id: 行相同>,
  "type": "<event_name，与 event: 行相同>",
  "data": { /* 各事件的负载，见 6.2 */ }
}
```

- 服务端只对白名单事件透传；未知事件名会被改写成
  `error` 帧（data 为 `{"error": "Unsupported assistant stream event"}`）。

### 6.2 事件目录

内核目录见 `runtime-kernel/src/contracts.rs`（`ChatSseEventName`），并与
`rust/fixtures/chat_sse_contracts.json` 的 `catalog` 对齐；`heartbeat` 与
`table_edit_suggestion` 是 handler 层附加事件，不在内核目录内。

| 事件 | data 结构 | 说明 |
| --- | --- | --- |
| `heartbeat` | `{"status": "connected"}`、`{"status": "processing", "phase": "<phase>"}`、`{"status": "complete"}` | 连接建立立即发 connected；长耗时阶段每 15s 发 processing，`phase` ∈ `message_start` / `memory_recall` / `generation` / `memory_retain`；收尾发 complete。仅保活，不携带业务状态。 |
| `message_start` | `{"message_id": "uuid", "conversation_id": "uuid", "role": "assistant"}` | 助手消息占位已创建。 |
| `memory_recall` | started：`{"message_id", "status": "started"}`；completed：`{"message_id", "status": "completed", "result_count": n}`；failed：`{"message_id", "status": "failed", "error": "..."}` | 仅会话开启记忆时出现；failed 后紧跟 `error` + `done(finishReason=error)`，不生成回复。 |
| `prompt_inspect` | `{"message_id", "model_info": {...}, "sections": [...], "messages": [...], "total_token_estimate": n, "context_usage": {...}}` | `model_info` 含 `model_preset_id/provider/model/base_url/temperature/top_p/max_tokens/reasoning_effort/thinking_mode` 及 `token_estimate_*` 元数据；`token_estimate` 为估算值（`token_estimate_mode = "rust_prompt_whitespace_estimate"`）。 |
| `thinking_chunk` | `{"message_id", "content": "..."}` | 目录内事件；当前 Rust 文本生成路径不产生该事件，客户端按可选处理。 |
| `content_chunk` | `{"message_id": "uuid", "content": "..."}` | 当前实现一次性携带完整回复内容（非逐 token），客户端按“整块到达”处理即可。 |
| `memory_retain` | started：`{"message_id", "status": "started"}`；processing：`{"message_id", "status": "processing", "operation_id": "..."}`；failed：`{"message_id", "status": "failed", "error": "..."}` | 仅记忆开启且回复非空时出现；failed 不影响回复本身。 |
| `image_job` | `{"job_id", "message_id", "status"}` | 目录内事件；当前文本生成路径不产生。 |
| `token_usage` | `{"provider", "model", "prompt_tokens", "cache_write_prompt_tokens", "cache_read_prompt_tokens", "completion_tokens", "total_tokens", "estimated_cost"}` | token 数为实际用量。 |
| `error` | `{"error": "..."}` 或 `{"message_id": "uuid", "error": "..."}` | 生成失败时发出，随后 `done(finishReason=error)`。 |
| `done` | `{"finishReason": "stop" \| "error", "usage": {"inputTokens": n, "outputTokens": n}}` | 流正常收尾。注意：fixture `chat_sse_contracts.json` 声明 `done` 必含 `message_id`，而当前 Rust 实现发的是 `finishReason`/`usage`，**以代码为准**，`message_id` 按可选处理。 |
| `table_edit_suggestion` | （当前实现不发送） | 仅在 handler 白名单中；客户端可忽略。 |

### 6.3 典型事件序列

成功：`heartbeat(connected)` → `message_start` → （`memory_recall`×2）→
（等待期穿插 `heartbeat(processing)`）→ `prompt_inspect` → `content_chunk` →
（`memory_retain`×2）→ `token_usage` → `heartbeat(complete)` → `done`。

生成失败：`...` → `error` → `heartbeat(complete)` → `done(finishReason=error)`。

### 6.4 断线重连

- 没有事件级断点续传。**重连 = 用同一个 `Idempotency-Key` 重新 POST 整个 run**：
  - 原 run 已完成 → 返回存储的完整帧转录（同样的 SSE 文本，原状态码），客户端按
    `event_id` 去重即可；
  - 原 run 仍在处理 → 409 `The idempotent request is still in progress`，稍后重试；
  - 换 key 重发 → 视为新请求（会重复扣费/产生新消息，禁止）。
- 重放窗口同样受 24h 幂等记录有效期约束。

## 7. Media

- `POST /media/upload`：`multipart/form-data`，单个 `file` 字段；201 返回
  `MediaAssetResponse { id, created_at, filename, mime_type, file_size, checksum,
  width?, height? }`。超限返回 413。需要 `Idempotency-Key`（按文件
  filename/mime/size/checksum 哈希校验重复）。
- `GET /media/{id}`：直接返回文件字节流，`Content-Type` 为资产的 `mime_type`，
  并带 `Content-Disposition`；不是 JSON。401/404 为 `ErrorBody` JSON。

## 8. Characters

- `POST /characters`：创建角色，201 返回 `CharacterResponse`。仅需 `name`
  （1–100 字符）；`memory_enabled` / `diary_enabled` / `moment_enabled` /
  `festivals_enabled` 省略时默认 `true`；模板与方案绑定字段（`*_template_id` /
  `*_scheme_id`）省略时自动填充当前用户的默认 prompt scheme。**不需要**
  `Idempotency-Key`。
- `GET /characters`：返回当前用户的全部角色（按 `created_at` 升序），响应体为
  `CharacterResponse` 数组，不分页。
- `CharacterResponse` 关键字段：`id`、`name`、`avatar_url?`、`is_default`、
  `memory_enabled`、各绑定 id（可为 `null`）、`diary_auto_rule` /
  `moment_auto_rule`（JSON 对象）。建会话 `POST /conversations` 的
  `character_id` 取这里的 `id`。

## 9. 再生成方式

```bash
cd rust && cargo run -p blackbox-api-shell --bin dump-openapi ../docs/backend-rust/openapi-mvp.json
```

不带参数则打印到 stdout。
