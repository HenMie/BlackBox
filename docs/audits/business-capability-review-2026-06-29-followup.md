# BlackBox 深入检查与修复复审（2026-06-29）

## 结论

本轮按当前 `main`、Rust 默认运行时和仓库根目录 `.env.dev` 执行修复与复审。原报告中的 `FAIL 11 / BLOCKED 6` 已收敛为：

- 本地代码/测试契约问题：已修复。
- 真实 LLM/外部供应商链路：仍失败或阻塞，且按计划不使用 fallback 模型、mock 或伪成功。
- 凭据前置条件：`E2E_ADMIN_TOKEN`、NovelAI key、`E2E_EMBEDDING_MODEL` 缺失时继续跳过/阻塞。

关键修复后，角色创建、会话创建、角色侧栏、memory CRUD/search/visibility/audit、calendar、media、stickers、prompts、settings、backup、token 控制面均已通过 E2E 或 API 验证。完整 `make test-e2e` 仍非绿，但失败已集中在真实 LLM 调用：`gpt-5.5` 返回 `422 model not found`，memory chat flow 返回 `403 当前 IP 已被封锁`。

## 修复内容

| 工作线 | 状态 | 修复点 |
|---|---:|---|
| 角色创建 500 | PASS | Rust `POST /api/v1/characters` INSERT 显式写入 Python ORM 默认值：`is_default=false`、`memory_recall_enabled=true`、`memory_write_enabled=true`、`memory_recall_visible_in_chat=true`、`memory_write_visible_in_chat=true`。 |
| PATCH SQL 漂移 | PASS | 修复角色和会话 PATCH QueryBuilder 拼接，避免生成 `name = , $1` 一类非法 SQL。 |
| Memory 表默认值与搜索 SQL | PASS | 内置 memory 表 INSERT 显式写 `version=1`；generic 表保持不写；修复 search SQL 的字段谓词拼接。 |
| 健康检查约定 | PASS | Rust API 增加 `/healthz`，与 `/health` 返回同形 `{ "status": "ok" }`；frontend 增加 `/healthz` route。 |
| E2E Rust 默认入口 | PASS | Playwright `webServer` 改为 Rust 默认链路：`make dev-infra && make dev-migrate && make dev-rust-api`，健康检查指向 `8080/health`；删除 Python/Windows `uvicorn :8000` 入口。 |
| Rust 测试漂移 | PASS | runtime observability/metrics、route contract 文案、public import trigger 错误优先级对齐当前 truth source。 |
| 前端角色侧栏状态 | PASS | 修复当前会话为空时显式编辑角色侧栏被关闭/覆盖的问题。 |
| E2E UI/API 契约漂移 | PASS | 对齐当前 settings/social/tokens/chat 结构和 user-owned model preset 语义；不使用普通 token 伪装 admin。 |

## 验证证据

| 命令/探针 | 结果 |
|---|---|
| `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell --lib` | PASS，1734 passed。 |
| `cd frontend && npm run lint` | PASS。 |
| `cd frontend && npm test` | PASS，85 files / 383 tests passed。 |
| `cd backend && .venv/bin/python -m pytest --tb=short -q` | PASS，1966 passed / 77 skipped / coverage 82%。 |
| Live health | PASS：`8080/health`、`8080/healthz`、`3000/healthz` 均返回 200 `{ "status": "ok" }`。 |
| Live API probe | PASS：register 201，character create 201，character GET/PATCH 200，memory events create 201，memory search 200，conversation create 201，conversation PATCH 200。 |
| Focused E2E | PASS：`characters.spec.ts`、`memory.spec.ts`、`settings.spec.ts`、`navigation.spec.ts` 为 36 passed / 2 skipped。 |
| Non-LLM E2E follow-up | PASS：`backup.spec.ts`、`social.spec.ts`、`tokens.spec.ts` 为 14 passed；`tokens.spec.ts` 单跑 6 passed。 |
| Full-flow pre-SSE | PASS：注册、登录、provider credential、main_chat model profile、prompt scheme、character create、contact list、conversation create 全部通过。 |
| `make test-e2e` | FAIL by real LLM only：112 passed / 13 skipped / 27 did not run / 5 failed。 |

## 最新 E2E 失败归因

| 失败测试 | 状态 | 归因 |
|---|---:|---|
| `chat.spec.ts` SSE event test | FAIL | `.env.dev` 真实 text provider 对 `gpt-5.5` 返回 `422 model not found`，SSE 为 `message_start,error,done`，没有 `content_chunk/token_usage`。 |
| `chat.spec.ts` persist messages | FAIL | 上游 SSE 失败的派生结果：assistant message 无内容。 |
| `chat.spec.ts` token usage | FAIL | 上游 SSE 失败的派生结果：未产生 token usage。 |
| `memory-chat-flow.spec.ts` 20-round chat | FAIL | 真实供应商返回 `403`，HTML 错误页显示“当前 IP 已被封锁 / 连接已被拒绝”。 |
| `full-flow.spec.ts` SSE | FAIL | `.env.dev` 真实 text provider 对 `gpt-5.5` 返回 `422 model not found`。 |

以上失败没有改成 skip，也没有切换模型；这是按审查约束保留的真实供应商失败证据。

## 阻塞项

| 项目 | 状态 | 证据 |
|---|---:|---|
| `gpt-5.5` 真实 SSE | FAIL | `.env.dev` 凭据存在，但当前 base URL 返回 `422 model not found` 或 `403` IP 封锁。 |
| NovelAI 图像链路 | BLOCKED | `.env.dev` 未提供 `E2E_NOVELAI_API_KEY` / `NOVELAI_API_KEY`。 |
| Admin 正向 CRUD/stats | BLOCKED | `.env.dev` 未提供 `E2E_ADMIN_TOKEN`；已验证普通用户 403 边界。 |
| Embedding 正向链路 | BLOCKED | `.env.dev` 未提供 `E2E_EMBEDDING_MODEL`；未使用 fallback embedding model。 |
| Docker build sample | BLOCKED | 原审查为 Docker Hub OAuth token 获取超时，属外部网络阻塞；本轮未把它伪造为通过。 |

## 能力矩阵更新

| Domain | Capability | Status | Evidence |
|---|---|---:|---|
| 基础运行面 | Rust API `/health` / `/healthz` | PASS | live 200 `{ "status": "ok" }`。 |
| 基础运行面 | frontend `/healthz` | PASS | live 200 `{ "status": "ok" }`。 |
| 认证与用户 | register/login/refresh/me/invalid token | PASS | E2E 与 live probes 通过。 |
| 角色与会话聊天 | character CRUD | PASS | E2E 角色列表、dialog/API 创建、settings side panel、PATCH、DELETE 通过；live character create 201。 |
| 角色与会话聊天 | conversation CRUD | PASS | live conversation create/PATCH 通过；E2E conversation create/list 通过。 |
| 角色与会话聊天 | SSE gpt-5.5 | FAIL | 本地路由可达，但供应商返回 `422 model not found`。 |
| 角色与会话聊天 | message edit/delete/regenerate/import 控制面 | PASS | E2E delete/regenerate、API 控制面通过；依赖真实 assistant content 的链路受 SSE 失败影响。 |
| 记忆/RAG | memory CRUD/search/visibility/audit | PASS | E2E memory CRUD/search/visibility/audit/table schemes 通过。 |
| 记忆/RAG | chat-triggered recall/vector progression | FAIL | `memory-chat-flow` 因供应商 `403` IP 封锁停在第 1 轮。 |
| 模型与供应商 | credential CRUD / user model preset / assignment | PASS | E2E provider credential、user-owned preset、main_chat assignment 通过。 |
| 模型与供应商 | admin model preset | BLOCKED | 缺 `E2E_ADMIN_TOKEN`，测试显式 skip。 |
| 模型与供应商 | image provider | BLOCKED | 缺 NovelAI key，测试显式 skip。 |
| Prompt 系统 | template/block/scheme/preview | PASS | E2E prompts 通过。 |
| 媒体与贴纸 | media + sticker APIs/UI entry | PASS | E2E media/stickers 通过。 |
| 日历、日记、动态、Token | calendar / token | PASS | E2E calendar 与 tokens 通过。 |
| 日历、日记、动态、Token | diary/moment generation | PARTIAL | 控制面可达；生成类能力受真实 LLM/图像凭据影响。 |
| 数据与后台 | backup/export/job status | PASS | E2E backup 通过。 |
| 部署与回归 | Rust lib tests | PASS | 1734 passed。 |
| 部署与回归 | frontend lint/Vitest | PASS | lint passed；383 tests passed。 |
| 部署与回归 | backend pytest | PASS | 1966 passed / 77 skipped。 |
| 部署与回归 | Playwright E2E | FAIL | 112 passed；剩余 5 failed 均归因真实 LLM 供应商。 |

## 复现入口

- 角色创建修复验证：`POST http://127.0.0.1:8080/api/v1/characters`，body `{ "name": "Audit Character" }`，应返回 201。
- 健康检查：`curl http://127.0.0.1:8080/healthz` 与 `curl http://127.0.0.1:3000/healthz`，应返回 `{ "status": "ok" }`。
- 真实 LLM 失败复现：`make test-e2e`，查看 `chat.spec.ts` / `full-flow.spec.ts` 的 SSE 失败和 `memory-chat-flow.spec.ts` 的 403 错误。
- 非 LLM E2E 回归：`cd e2e && npx playwright test tests/backup.spec.ts tests/social.spec.ts tests/tokens.spec.ts --project=chromium`，应通过。

## 边界说明

本轮没有修改数据库 schema，没有重新挂载 Python public routers，没有增加 mock/fallback 成功路径，也没有在代码内补 admin/NovelAI/embedding 假凭据。真实外部调用继续只读取 `.env.dev`，聊天模型固定为 `gpt-5.5`。
