# BlackBox Rust 后端 OpenAPI 契约手册（iOS 客户端，一期 MVP + 二期功能域）

本文档与 `docs/backend-rust/openapi-mvp.json` 配套使用。JSON 由
`cargo run -p blackbox-api-shell --bin dump-openapi`（可带一个输出路径参数）
从代码注解生成，覆盖一期 MVP 端点与二期功能域（diary、usage、data 备份/导出、
prompts、model-presets）；本文档补充 OpenAPI 表达不了的流式协议、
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
- `POST /auth/refresh`：**refresh token 一次性使用，零重放窗口**。会话与
  refresh token 持久化在 PostgreSQL（`auth_sessions` / `auth_refresh_tokens`，
  仅存 token 的 keyed HMAC 摘要，不存明文）；refresh 在同一事务内
  `SELECT ... FOR UPDATE` 锁定当前 token，标记 `used_at` 后签发同会话的新
  token。任何 refresh token 第二次使用返回 401 `auth_refresh_replayed` 并吊销
  整个会话 family。**客户端必须串行化刷新**：同一时刻只允许一个 refresh 请求
  在飞，拿到新 token 对后原子替换本地存储；并发刷新只有一个成功，另一个收到
  401 重放错误。
- refresh / logout 的 401 为不可重试语义（`retryable=false`），稳定错误码：
  `auth_refresh_revoked`（未知或已轮换掉的 token）、`auth_refresh_replayed`
  （检测到重放，family 已吊销）、`auth_session_revoked`（logout / logout-all /
  管理员吊销的会话）、`auth_account_disabled`（账号被禁用）。收到任一 401 后
  客户端必须重新登录。
- access token 过期后一律走 refresh，401 `unauthorized` 即触发刷新流程。
- `POST /auth/logout`（204）：登出并吊销该 refresh token 所属会话。请求体与
  refresh 相同（`{ "refresh_token": "..." }`），不需要 access token。服务端校验
  签名 / exp / token 类型与 token 摘要后吊销会话。此后该会话的 refresh token
  再调 `/auth/refresh` 一律 401 `auth_session_revoked`；重复 logout 同一会话
  也返回 401 `auth_session_revoked`。客户端在拿到 204 或 401 后都应丢弃本地
  token 对。
- `POST /auth/logout-all`（204，需 access token）：吊销当前用户全部会话，
  所有设备的 refresh token 立即失效（401 `auth_session_revoked`）。
- `POST /auth/change-password`（200，需 access token）：用户自助修改密码。
  请求体 `ChangePasswordRequest { current_password, new_password }`（新密码至少
  8 字符，否则 422；当前密码错误返回 401 `code: "invalid_current_password"`，
  客户端不得将该 401 当作登录失效触发刷新）。在同一事务内更新密码哈希、吊销
  全部旧会话（`password_change`），并签发新的 `TokenResponse` 保持当前设备在线。
- 一次性兼容说明：本次改造部署后，之前签发的 refresh token 没有对应数据库
  会话记录，会在 refresh 时收到 401 `auth_refresh_revoked`——用户需重新登录，
  服务端不做隐式会话补建。
- 过期 / 已吊销记录保留超过 refresh TTL 后由 scheduler 的 auth 清理任务
  （每日）删除。

## 4. 分页：cursor 与 offset

适用于 `GET /conversations`、`GET /conversations/{id}/messages`
（以及 `GET /media`，未纳入 JSON 但行为一致）的 **cursor 分页**：

- 请求参数：`?cursor=<opaque string>&limit=<1..100>`。
- `limit` 省略默认 50；为 0 或超过 100 返回 400。
- 响应：`{ items|messages, next_cursor, has_more }`。`has_more=false` 时
  `next_cursor` 为 `null`，分页结束。
- cursor 是不透明字符串（base64url 编码的 `{timestamp, id}`），客户端不得解析。
- **cursor 非法（无法解码、前后有空白等）返回 400 `Invalid pagination cursor`**，
  客户端应丢弃该 cursor 并从头拉取。
- 排序：会话列表按 `updated_at desc`；消息列表按 `created_at asc`。
- **消息列表翻页方向（二期 B5）**：`GET /conversations/{id}/messages` 额外支持
  `?order=desc`（省略默认 `asc`，行为完全不变）。`desc` 时按
  `created_at desc, id desc` 从最新一页开始返回，`next_cursor` 指向本页最旧一条，
  续传取严格更早的消息；cursor 编码不变，`order` 只接受 `asc`/`desc`，
  其他取值按参数校验失败处理。

**offset 分页**（二期）：`GET /usage/tokens/history` 不用 cursor，而是
`?offset=<n>&limit=<1..500>`（limit 默认 100），响应为纯数组、无
`next_cursor`/`has_more`，客户端按「返回数量 < limit 即到底」判断。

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
| `heartbeat` | `{"status": "connected"}`、`{"status": "processing", "phase": "<phase>"}` | 连接建立立即发 connected；长耗时阶段每 15s 发 processing，`phase` ∈ `message_start` / `memory_recall` / `generation` / `memory_retain`。仅保活，不携带业务状态。 |
| `message_start` | `{"message_id": "uuid", "conversation_id": "uuid", "role": "assistant"}` | 助手消息占位已创建。 |
| `memory_recall` | started：`{"message_id", "status": "started"}`；completed：`{"message_id", "status": "completed", "result_count": n}`；failed：`{"message_id", "status": "failed", "error": "..."}` | 仅会话开启记忆时出现；failed 后紧跟 `error` + `done(finishReason=error)`，不生成回复。 |
| `prompt_inspect` | `{"message_id", "model_info": {...}, "sections": [...], "messages": [...], "total_token_estimate": n, "context_usage": {...}}` | `model_info` 含 `model_preset_id/provider/model/base_url/temperature/top_p/max_tokens/reasoning_effort/thinking_mode` 及 `token_estimate_*` 元数据；`token_estimate` 为估算值（`token_estimate_mode = "rust_prompt_whitespace_estimate"`）。 |
| `thinking_chunk` | `{"message_id", "content": "..."}` | 目录内事件；当前 Rust 文本生成路径不产生该事件，客户端按可选处理。 |
| `content_chunk` | `{"message_id": "uuid", "content": "..."}` | 正文为新增差量；上游每次产生正文即可追加发送，客户端按事件序号去重后追加。 |
| `memory_retain` | started：`{"message_id", "status": "started"}`；processing：`{"message_id", "status": "processing", "operation_id": "..."}`；failed：`{"message_id", "status": "failed", "error": "..."}` | 仅记忆开启且回复非空时出现；failed 不影响回复本身。 |
| `image_job` | `{"job_id", "message_id", "status"}` | 目录内事件；当前文本生成路径不产生。 |
| `token_usage` | `{"provider", "model", "status", "prompt_tokens", "cache_write_prompt_tokens", "cache_read_prompt_tokens", "completion_tokens", "total_tokens", "estimated_cost"}` | `status=reported` 为上游真实用量；`unknown` 时数值为 null，不记为实际零。 |
| `error` | `{"message_id": "uuid", "error": "...", "code": "..."}` | 生成失败或进程中断时发出；保留先前正文，仍须等待 `done` 确认持久化终态。 |
| `done` | `{"message_id", "finishReason", "status", "usage": {"inputTokens", "outputTokens", "status"}}` | 消息、用量及幂等转录提交后发送。status 为 complete/error/incomplete/cancelled；finishReason 为 provider 的 stop/length/content_filter，或 error/interrupted/cancelled。缺少实际 usage 时 token 数为 null。 |
| `table_edit_suggestion` | （当前实现不发送） | 仅在 handler 白名单中；客户端可忽略。 |

### 6.3 典型事件序列

成功：`heartbeat(connected)` → `message_start` → （`memory_recall`×2）→
（等待期穿插 `heartbeat(processing)`）→ `prompt_inspect` → `content_chunk`×N →
（`memory_retain`×2）→ `token_usage` → `done`。

生成失败：`...` → `error` → `done(finishReason=error)`。

### 6.4 断线重连

- 没有事件级断点续传。**重连 = 用同一个 `Idempotency-Key` 重新 POST 整个 run**：
  - 原 run 已完成 → 返回存储的完整帧转录（同样的 SSE 文本，原状态码），客户端按
    `event_id` 去重即可；
  - 原 run 仍在处理 → 409 `The idempotent request is still in progress`，稍后重试；
  - 换 key 重发 → 视为新请求（会重复扣费/产生新消息，禁止）。
- HTTP 断线只停止该连接的投递，原生成继续完成。运行中的 journal 不因 24h 到期删除；完成的转录保留24h，从最终提交时起计。即使转录已过期，已存在的 assistant ID 也会阻止重复生成。
- 原执行进程消失时，从持久化 journal 恢复正文并写入 interrupted 终态；不再次调用模型。
- 用户主动停止：`POST /conversations/{id}/runs/{assistant_message_id}/cancel`。返回 202 表示取消请求已登记或 run 已终结；空闲上游期间通过心跳检查取消，当前间隔 15s。
- 完整状态转换及升级说明见 [chat-streaming-v1.md](chat-streaming-v1.md)。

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

## 9. Diary（二期，只读为主）

- `GET /diary?character_id=&date=`：按日期取单条日记，200 返回
  `DiaryEntryResponse`；无记录返回 404。
- `GET /diary/list?character_id=&from=&to=`：日期区间（闭区间）列表，
  按 `entry_date` 降序，响应 `DiaryListResponse { entries, total }`，不分页。
  `from > to` 返回 400。
- `GET /diary/dates?character_id=&year=&month=`：当月有日记的日期列表（升序），
  用于月历打点；year 限 1900–2100、month 限 1–12，否则 422。
- `POST /diary/generate`：为指定 `target_date` 触发生成。已存在或当日无互动时
  返回 409（detail 分别为 `... already_exists` / `... no_interactions`），
  客户端应把 409 视为「已生成/无需生成」而非错误。
- **Hindsight 降级（五期）**：日记生成不再因记忆服务故障失败。记忆召回失败时
  以空记忆上下文继续生成；写回（retain）失败时日记正常返回，
  `DiaryEntryResponse.memory_sync_status` 落为 `failed` 并带公开安全的
  `memory_sync_error`（不含 URL / 内部标识）。状态机与日历纪念日一致：
  `pending` →（retain 受理）→ `processing`（带 `memory_operation_id`）→
  `completed` / `failed`；`memory_enabled=false` 时保持 `pending` 且不发请求。
  读端点（`GET /diary`、`GET /diary/list`）会对账 `processing` 操作，
  Hindsight 不可用时降级跳过、不影响读取。
- `POST /diary/{entry_id}/memory-sync`：重试记忆同步（对齐纪念日语义）。
  记忆未启用或 `completed`/`processing` 返回 409；`failed` 且有 operation_id
  时走 Hindsight operation retry，否则重新 retain。
- iOS 二期只消费只读端点；generate 已一并入档备用。

## 10. Usage（token 消耗统计，二期）

- `GET /usage/tokens/history`：明细流水，**offset 分页**（见 §4），按
  `created_at` 降序；可按 `from_date`/`to_date`（YYYY-MM-DD，闭区间）与
  `task_type`（如 `main_chat`、`diary`、`moment`）过滤。每条
  `TokenUsageEntry` 带 `effective_config`：该次调用实际生效配置的任选
  JSON 快照（schema 未约束）。文本生成路径给的是 `provider`/`model` +
  `max_output_tokens`/`temperature`/`top_p`/`top_k`/`reasoning_*`/
  `response_format`/`parallel_tool_calls`/`thinking_mode`（未设置的参数为
  `null`）；视觉（贴纸打标）路径只给 `task_type="vision"`/`provider`/`model`。
- `GET /usage/tokens/summary`：按 日 × task_type 的汇总（`TokenUsageSummary`
  数组，按日期降序），合并每日聚合表与尚未聚合的当日流水，无需客户端去重。
- `POST /usage/tokens/aggregate?target_date=`：手动触发当前用户的每日聚合
  （缺省聚合昨天 UTC），返回 `{ rows_aggregated }`。通常由服务端定时任务完成，
  客户端一般不需要调用。

## 11. Data 备份 / 导出（二期）

**异步 job 模式**：`POST /data/export`、`POST /data/backup`、`POST /data/restore`
都只是启动 job，返回 `{ job_id, status: "pending", message, ... }`；客户端轮询
`GET /data/jobs/{job_id}` 直到 `status` 为 `completed` / `failed`（job 的
`result` 字段为 job 类型相关的自由 JSON）。job 串行冲突返回 409。

- `POST /data/export`：启动导出；完成后
  `GET /data/export/{job_id}/download` 下载 `.tar.gz`（支持 `Range`，
  206 断点续传；job 未完成返回 400，文件缺失返回 404）。
- `GET /data/exports`：导出历史，`download_ready=true` 才可下载。
- `GET /data/backups`：可恢复的备份列表（按文件名即日期降序）。
- `POST /data/backup { target_date }`：启动指定日期的备份 job。
- `POST /data/restore { filename }`：**破坏性**——用命名备份归档替换当前数据，
  恢复期间数据只读；filename 必须在 `/data/backups` 列表中，否则 404。
- `POST /data/import?mode=replace`：**破坏性**——multipart 上传 `.tar.gz`/`.tgz`
  归档（单 `file` 字段，上限 500MB），**同步执行**（非 job），成功返回
  `ImportSuccessResponseContract`；仅支持 `replace` 模式。非法归档 / 超限
  返回 400，缺 file 字段或 mode 不支持返回 422。

## 12. Prompts：模板 / 块 / 方案（二期）

层级关系：**方案（scheme）→ 模板（template）→ 块（block）**。scheme 按
`scope`（`chat`/`diary`/`moment`）引用一个同 scope 的 template；角色通过
`chat_scheme_id`/`diary_scheme_id`/`moment_scheme_id` 绑定 scheme（或旧式直接
绑定 `*_template_id`）。block 属于 template，按 `order_no` 排序渲染。

- 模板：`GET/POST /prompts/templates`，`GET/PATCH/DELETE
  /prompts/templates/{id}`，`POST /prompts/templates/{id}/duplicate`，
  `GET /prompts/templates/{id}/bound-characters`。
- 块：`GET/POST /prompts/templates/{id}/blocks`，`PATCH/DELETE
  /prompts/blocks/{id}`，`POST /prompts/templates/{id}/blocks/reorder`
  （`block_ids` 全量按新顺序提交，返回重排后的完整列表）。
- 方案：`GET/POST /prompt-schemes`，`GET/PATCH/DELETE /prompt-schemes/{id}`，
  `GET /prompt-schemes/{id}/bound-characters`。
- `GET /prompts/variables`：统一变量目录（`scope` 参数仅为提示，不改变返回）。
- `POST /prompts/render-preview`：渲染预览；`total_token_estimate` 是
  字符数 / 4 的确定性启发估算，仅在有可用 model preset 上下文时给出
  （`token_estimate_available` 标记），不要当作精确 token 数。

关键语义：

- 首次 list 会自动补齐每个 scope 的默认模板/方案（`is_default=true`）。
- **默认模板/方案受保护**：改受保护字段或删除返回 403；默认模板的块不可
  增删改（403）；要自定义请先 duplicate。
- 删除仍被角色绑定的方案返回 409。
- `PATCH` 模板/方案的 `character_id`/`template_id` 是三态字段：省略保持、
  `null` 清除、传值设置（schema 上表现为可空 UUID）。
- create/update 请求体 `deny_unknown_fields`，多传字段返回 422。

## 13. Model Presets（二期，聊天页模型选择器）

- `GET /model-presets`：全局（非用户私有）、已启用且校验通过的 preset 列表，
  按 `created_at` 升序；`?preset_type=` 过滤（取值 `text` /
  `image_generation`，其他值 400）。
- `GET /model-presets/{id}`：单个 preset；已禁用、校验失败或目录下架的
  preset 返回 404。
- 响应含定价（`*_price_per_million`）、`context_window`、`capabilities`
  （自由 JSON）等，供选择器展示与估算；不含任何密钥明文（只有 `key_hint`）。
- 按会话切换模型：`PATCH /conversations/{id}`，body 带 `model_preset_id`
  + `generation_config`（改 preset 时必须同请求携带）。
  会话当前模型读 `ConversationResponse.model_preset_id` / `preset_name`。
- **切换时不要回带会话旧配置**：`generation_config` 服务端会按**目标 preset**
  的能力与 `max_output_tokens` 逐项校验（`top_k`/`presence_penalty`/
  `frequency_penalty`/`seed`/`reasoning_budget`/`reasoning_enabled`/
  `response_format`/`parallel_tool_calls` 只在对应 capability 为真时接受）；
  旧配置里属于上一个模型的 `temperature`/`top_p`/`max_tokens`/`thinking_mode`
  会直接 400。正确做法是按目标 preset 重置：`temperature`/`top_p`/
  `reasoning_effort` 省略（`null`）、`thinking_mode="auto"`、`max_tokens`
  取该 preset 的输出上限内（iOS `ModelSelectorStore.defaultGenerationConfig`
  同此语义）。校验不过返回 400；
  参数超出 preset 上限时错误文案会带上限值。

## 14. Conversations：幂等创建与删除清理

- `POST /conversations` 是**幂等创建**：同一（用户 × 伙伴 × 身份）只允许一个
  active 会话。解析请求体 `user_profile_id`（省略时用默认身份兜底）后：
  - 已存在 active 会话 → **200 OK**，返回既有会话（**请求体里的 `title` 被忽略**，
    既有会话的标题保持不变）；
  - 不存在（或仅有 `archived` 会话）→ 新建，**201 Created**。
  - 客户端用状态码区分「新建」与「复用」；`Idempotency-Key` 重放会原样返回
    当初存储的状态码与响应体。
- `DELETE /conversations/{id}`（204）：删除会话行与其消息，并连带清理记忆：
  - 先删除 Hindsight 记忆库中该会话的文档（`conversation:{id}`）；Hindsight
    不可用（非 404 错误）时整个删除失败；
  - 删除成功后，若该（伙伴 × 身份）已无其他 active 会话，再**尽力而为**删除
    该身份的 `relationship-{user_profile_id}` 心智模型——失败仅记日志、不影响
    204 响应，404（模型不存在）视为成功。客户端文案可按「TA 会忘掉这段经历」
    表述，心智模型清理失败属边缘情况，无需单独提示。
- `POST /conversations/{id}/import?format=sillytavern|lobehub`（200）：
  `multipart/form-data` 上传单个 `file` 字段（SillyTavern `.jsonl` 或 LobeHub
  `.json`），将历史聊天记录（含推理/思考段）导入到指定会话，返回
  `ChatImportResponse { imported_count, skipped_count, source_format, message }`。

## 15. Memory:手动写入记忆(「告诉 TA 要记住的事」)

- `POST /memory/{character_id}/memories`:用户手动向指定伙伴的记忆库写入一条
  记忆。请求体 `ManualMemoryRequest { content, user_profile_id }`:
  `content` trim 后非空、上限 4000 字符,否则 422;`user_profile_id` 必须是
  当前用户的身份,否则 404(角色不属于当前用户同样 404)。
- retain 是异步的:成功返回 **202** `ManualMemoryResponse { operation_id }`,
  客户端可经 `GET /memory/{character_id}/operations/{resource_id}` 轮询进度。
- 归因约定:记忆带 `profile:{user_profile_id}` 与 `source:manual` 两个 tag,
  metadata 含 `source: "manual"` / `profile_id` / `profile_name`;
  **不绑定任何会话**(无 `document_id` / `conversation:*` tag),删除会话窗口
  不会清掉手动记忆。
- 角色的 `memory_enabled = false` 时返回 409。

## 16. Admin：重置用户密码（服务端管理端点，非 iOS 契约）

以下端点属于管理员后台，不在 iOS 客户端契约（`openapi-mvp.json`）范围内，
此处仅作记录：

- `POST /api/v1/admin/users/{user_id}/reset-password`：管理员重置指定用户密码。
  请求体 `{ "password": "..." }`，密码最少 8 个字符（与创建用户规则一致），
  否则 422；目标用户不存在返回 404。要求 admin 鉴权，非管理员 401/403。
- 成功返回 **204**，无响应体。密码由服务端 bcrypt 哈希后写入 `password_hash`，
  整个更新与审计写入包在一个事务里。允许管理员重置自己的密码。
- 审计：`admin_audit_logs` 记录 `user.password_reset`，detail 只含目标用户的
  `email` / `username`，**不写入新密码**（明文或哈希）。
- 会话失效：密码更新与吊销该用户全部会话（`auth_sessions`）在同一事务提交，
  旧 refresh token 立即 401 `auth_session_revoked`；用户用新密码重新登录即可。
  access token 仍在原短 TTL 内有效，但无法再换出新 token（见第 3 节）。

## 17. Moments（动态，二期，iOS 接入前置）

- `GET /moments/feed?character_id=&cursor=&limit=`：游标分页（见 §4），按
  `published_at` 降序；`limit` 1–50（默认 20）。每条 `MomentResponse` 内嵌
  `media[]`、`interactions[]` 及 `like_count` / `comment_count` / `user_liked`。
- `POST /moments/generate`：为指定 `character_id` 触发 TA 发一条动态，
  200 返回 `MomentResponse`；`trigger_type` 缺省 `manual`，限
  `manual|random|event`，否则 422。
- `PUT /moments/{moment_id}/like`：提交 `MomentLikeUpdate { liked }` 目标状态，
  200 返回 `LikeMomentResponse { liked }`；同目标重放不反转、不重复计数。
  旧 POST 切换接口已移除，API 与客户端需同步升级。
- `POST /moments/{moment_id}/comment`：发表评论，201 返回
  `MomentInteractionResponse`。请求体
  `MomentCommentCreate { content, user_profile_id }`：`content` 1–2000 字符，
  否则 422；`user_profile_id` **必填**且必须属于当前用户，否则 404
  （detail `User profile not found`，与 memory 域的 profile 归属校验语义一致）。
- `GET /moments/{moment_id}/interactions`：单条动态的互动列表，按
  `created_at` 升序。

**身份归因约定**：

- 用户评论（`actor_type = "user"`）带 `user_profile_id` 与
  `user_profile_username`（join 自 `user_profiles`），iOS 据此显示
  「以某某的身份」小标；AI 回复（`actor_type = "ai"`）两个字段均为 `null`。
- 身份被删除后评论保留，但归因字段回落为 `null`（FK `ON DELETE SET NULL`），
  客户端需对 `user_profile_username = null` 做降级显示。

**AI 回复约定**：

- 用户评论成功后服务端 enqueue `rust.moments.ai_reply.execute` 到 Redis 可靠
  队列，worker 异步生成 TA 的回复（回复 id 由源评论 id 派生，天然幂等）；
  回复不在评论响应里同步返回，客户端通过刷新 feed / interactions 获取。
- 回复生成的 prompt 会注入评论者身份名，TA 的回复会自然称呼对方。

## 18. 再生成方式

```bash
cd rust && cargo run -p blackbox-api-shell --bin dump-openapi ../docs/backend-rust/openapi-mvp.json
```

不带参数则打印到 stdout。
