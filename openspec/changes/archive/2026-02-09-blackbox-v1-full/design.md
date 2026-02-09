## Context

BlackBox 是一个全新的多用户 RAG 记忆增强 AI 聊天系统。当前无现有代码，从零开始构建。

**技术栈**: Python FastAPI (后端) + Next.js 14+ App Router (前端) + PostgreSQL + pgvector + Redis + TaskIQ + Docker Compose

**已确认约束**:
- 向量维度: 默认 4096 (Qwen3-Embedding-8B)，每 AI 人物可绑定不同 embedding 模型/维度
- JWT: 滑动刷新 (Access TTL=15min, Refresh TTL=7d, Refresh Token 旋转)
- 记忆冲突: 用户优先 + 版本锁 (每条记忆一个 version 字段，AI 回写时 CAS 检查)
- 记忆开关: 用户可独立控制每人物的 recall/write
- 前端输入: Phase 1 即使用 TipTap
- 备份: 每日自动备份，7 天滚动，手动恢复
- 部署: Docker 映射端口，nginx 由服务器另配

## Goals / Non-Goals

**Goals:**
- 构建完整的 RAG 记忆管线，实现 AI 跨会话长期记忆
- 多用户隔离、多 AI 人物独立记忆体系
- 多 LLM 提供商统一网关（OpenAI/Gemini/Claude + NovelAI/Nano Banana 生图）
- 可视化 Prompt 模板编辑器
- 社交功能（日记、朋友圈）并入记忆系统
- 表情包系统（AI 发送+识别）
- 响应式移动端 + PWA

**Non-Goals:**
- 不处理 nginx 配置（服务器另配反向代理）
- V1 不实现数据导入（酒馆/LobeHub）、自定义记忆表、音乐功能
- 不做本地 Embedding 模型部署（纯 API 调用）
- 不做多租户企业级隔离（小规模多用户）
- 不做实时协作/多设备同步

## Decisions

### D1: 向量维度策略 — 每人物独立维度

**选择**: 每个 AI character 在 `ai_characters` 表中记录 `embedding_model` 和 `embedding_dim` 字段。`chat_memory_vectors.embedding` 列使用不带维度约束的 `vector` 类型。

**替代方案**:
- 固定 1536 维: 限制模型选择
- Matryoshka 降维: 精度损失不可控

**理由**: 用户可自由选择 embedding 模型。pgvector 支持不定维度列，HNSW 索引按 character_id 分区创建。查询时通过 `WHERE character_id = ?` 过滤确保维度一致。

**实现细节**:
- `ai_characters` 表增加 `embedding_model TEXT` 和 `embedding_dim INT DEFAULT 4096`
- 首次为某 character 执行 embedding 时锁定维度
- HNSW 索引通过 partial index 按 character_id 分组创建

### D2: JWT 滑动刷新 + Refresh Token 旋转

**选择**: Access Token TTL=15min, Refresh Token TTL=7d。每次 refresh 时发放新 RT 并将旧 RT 加入黑名单。

**实现**:
- Redis SET 存储已使用的 RT (`used_rt:{jti}`, TTL=7d)
- Refresh 时检查 RT 是否在黑名单中
- 检测到重放攻击（已使用的 RT 再次使用）时，吊销该 token family

**替代方案**: 静态刷新 (简单但安全性低)

### D3: 记忆冲突 — 用户优先 + CAS 版本锁

**选择**: 每条记忆记录增加 `version INT DEFAULT 1` 字段。AI 异步回写时执行 `UPDATE ... SET ... WHERE id = ? AND version = ?`。若受影响行数为 0，表示用户已修改，丢弃 AI 更新。

**实现**:
- 所有 6 张记忆表增加 `version INT DEFAULT 1`
- 用户手动编辑: 直接写入，version+1
- AI 自动回写: 读取当前 version → LLM 分析 → 尝试 CAS 写入 → 失败则 log + 丢弃
- `memory_audit_log` 记录所有变更（含失败的 AI 写入）

### D4: 记忆召回/写入独立开关

**选择**: `ai_characters` 表增加 `memory_recall_enabled BOOLEAN DEFAULT true` 和 `memory_write_enabled BOOLEAN DEFAULT true`。

**影响**:
- `recall=false`: Prompt 组装跳过所有 memory 变量注入 + RAG 检索
- `write=false`: 不触发异步记忆回写 + 不更新结构化表
- 两者独立控制，用户可在聊天中随时切换

### D5: SSE 事件协议

**选择**: 标准 SSE 格式，事件类型包括:

| 事件 | payload | 说明 |
|------|---------|------|
| `message_start` | `{msg_id, role}` | 流开始 |
| `content_chunk` | `{delta, index}` | 文本块 |
| `memory_trigger` | `{table, action, ids}` | 记忆触发 |
| `memory_update` | `{table, diff}` | 记忆更新 |
| `image_job` | `{job_id, status, url?}` | 生图状态 |
| `token_usage` | `{prompt, completion, cost}` | Token 用量 |
| `error` | `{code, message}` | 错误 |
| `done` | `{usage_summary}` | 流结束 |

### D6: 文件上传 — 直接上传

**选择**: `POST /api/v1/media/upload` 直接接收 multipart/form-data。不使用 presigned URL。

**理由**: 本地文件存储无需 presigned URL。文件存储在 `storage/uploads/{user_id}/{year}/{month}/{filename}` 路径下。

### D7: 自动备份策略

**选择**: TaskIQ 定时任务每日凌晨执行:
1. `pg_dump` 导出该用户数据（按 user_id 过滤的 SQL）
2. 打包该用户的 `storage/uploads/{user_id}/` 文件
3. 合并为 `.tar.gz` 存储到 `storage/backups/{user_id}/YYYY-MM-DD.tar.gz`
4. 清理超过 7 天的备份文件

**恢复**: 用户在设置页选择可用备份 → 确认 → 后端解包恢复。恢复期间该用户数据只读。

### D8: Phase 分层依赖

```
Phase 1 (基础) → Phase 2 (LLM) → Phase 3 (RAG) → Phase 4 (Prompt)
                                                       ↓
Phase 5 (多模态) → Phase 6 (生图) → Phase 7 (社交) → Phase 8 (前端) → Phase 9 (集成)
```

Phase 1-4 构成 MVP 核心循环（Auth → Chat → Memory → Prompt）。

## Risks / Trade-offs

| 风险 | 严重度 | 缓解 |
|------|--------|------|
| pgvector 不定维度列无法创建全局 HNSW 索引 | 高 | 按 character_id partial index；查询始终带 character_id 过滤 |
| Refresh Token 旋转的竞态条件（多设备同时刷新） | 中 | Redis 分布式锁 `refresh_lock:{user_id}`，锁 TTL=5s |
| 用户级备份 pg_dump 性能（大量数据） | 中 | 使用 `COPY ... WHERE user_id = ?` 逐表导出而非全库 dump |
| TipTap 移动端键盘兼容性 | 中 | 使用 `dvh` 视口单位 + `visualViewport` API |
| TaskIQ worker 单点故障 | 低 | Docker 健康检查 + 自动重启 |
| SSE 连接断开后消息丢失 | 中 | 客户端维护 `last_event_id`，重连时从该 ID 恢复 |
