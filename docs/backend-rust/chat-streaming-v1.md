# 聊天增量输出与恢复契约

状态：2026-09-06 实施契约；各项实现/验证状态见审校报告。

## 数据流

模型 SSE → provider-gateway 的增量事件 → 注入的 Runtime 网关 → 聊天 run 的持久化事件 → HTTP SSE → iOS / Web 消费者。

模型请求仍复用现有模型选择、参数、认证、图片编码和定价规则。日记/动态等完整结果调用保留完整结果接口。增量路径不能调用完整生成后再切块。

## 事件与完成条件

- 继续使用协议版本 1：SSE `id/event/data` 与 JSON 信封的 `event_id/type/data` 对齐，事件 ID 在同一 run 内稳定递增。
- `content_chunk.data.content` 始终是新增正文，客户端仅追加一次。心跳、prompt 信息和模型思考内容均不计作首段正文。
- `message_start`、`error` 和 `done` 均带 `message_id`；`error` 保留 `error` 文案字段，并可附稳定错误码。`done` 明确 `finishReason`。
- 正常结束要求 provider 的明确完成证据，不能把意外 EOF 或解析错误当成功；完成前允许多次正文事件。
- usage 可用时发送真实用量，并且只记账一次。不可用时显式标明未知；不得把缺失 usage 转成实际 0。中断也不能伪造实际用量。
- `done` 的成功状态只能在最终消息和幂等结果持久化成功后发送。正文、保存的消息与重放转录必须一致。
- 部分正文后失败，保留正文并标记失败/中断。后续用户主动重新生成属于新 run；网络恢复仍属于原 run。

## 断线与进程中断

1. HTTP 消费者离开或断线，仅停止该连接的投递；已经开始的模型生成继续完成、持久化和计账。
2. 同一 `Idempotency-Key` 及相同请求体对应同一 run。生成中重放保持明确的 409 in-progress；完成后重放持久化转录。客户端按事件 ID 去重。
3. 使用 PostgreSQL 会话 advisory lock 证明原 run 是否仍有执行者；锁连接由该 run 持有，执行结束或进程死亡即释放。该连接不能在带锁状态放回普通查询连接池。
4. 生成中的正文事件追加写入 journal。进程终止后，下一次原请求恢复先判定执行者已消失，再用 journal 恢复部分正文，写入 interrupted 终态；不能自动再次调用模型。
5. 同一 run 的最终消息状态、可用 usage 的记账和幂等结果收尾保持一致；已完成的重放不再执行模型或记忆写回。
6. iOS 当前没有正在生成时的“停止生成”动作，只有取消排队消息及用于恢复的连接取消。连接取消继续按恢复语义处理；Web 如提供主动停止，则必须明确区分停止等待与服务端取消，按实际调用链核验。

## 持久化改造边界

- 新增与幂等请求绑定的 run 元数据和追加事件 journal，记录消息归属、状态、序号、正文与可用 usage 信息。
- 运行中不反复重写完整转录。最终转录生成后与结果一起提交，journal 可在同一收尾事务中清理，避免长期保存两份数据。
- 新迁移仅新增表/索引或必要约束，不重写现有聊天历史。部署时先迁移再启动新服务，并停止旧实现接受新的聊天写入。
- 旧无服务器归属的客户端缓存不直接绑定到任意服务器；已验证归属的历史从服务器重建。旧 pending run 的恢复必须有服务器侧证据，未知归属请求不能自动重发。
- 实施中若现有代码不能满足上述原子性或所有权，修订具体存储实现，不放宽完成条件。

## Provider 证据与复用选择

- [OpenAI Chat Completions streaming events](https://developers.openai.com/api/reference/resources/chat/subresources/completions/streaming-events)：消费 `choices[].delta`，请求末尾用量；结束原因与流终止标识分别处理。
- [Claude streaming](https://platform.claude.com/docs/en/build-with-claude/streaming)：正文来自 text delta；usage 为累积统计；区分流内 error 与 message_stop。
- [Gemini generate-content API](https://ai.google.dev/api/generate-content)：使用 `streamGenerateContent?alt=sse`，请求配置与完整生成一致；根据响应的 finishReason 确認完成。
- 采用 [sse-core / sse-rs](https://github.com/PizzasBear/sse-rs)：Rust、20 Stars、0 forks，最近推送为 2026-07-31；crate `0.2.3` 声明 MIT OR Apache-2.0。只启用 std/stream 解析功能，关闭库的默认应用尺寸上限，不使用重连/退避工具；每个付费模型请求只发起一次。项目较新，仍以本项目的断包、BOM、UTF-8 和 EOF 用例作为验收依据。
- 未采用 [eventsource-stream](https://github.com/jpopesculian/eventsource-stream)：39 Stars、13 forks、2024-08-15 后无推送，源码确认 UTF-8 BOM 的字节切片可 panic，且[修复 PR #10](https://github.com/jpopesculian/eventsource-stream/pull/10)仍未合并。也检查了 sse-stream 0.2.6，其对部分合法 SSE 字段形式的严格拒绝不适合这里的兼容需求。

检索以现有 reqwest/Rust 能力为起点，查阅官方协议及 GitHub parser 仓库、源码与发布版本。这里只复用通用解析接口；模型适配、生命周期和计费由 BlackBox 自身实现。

## 必须验证的边界

- 控制上游只释放第一段，证明服务端及客户端均在最后一段释放之前消费正文。
- 所有已支持文本适配器：多段正文、UTF-8 跨包、usage 在末尾、空 delta、正常终态、错误和未完成 EOF。
- 断连前已有正文、原 run 仍在执行、原 run 已完成、进程死亡、请求体冲突、同键并发请求。
- 用户切换账号、会话或身份后旧任务不能更新新页面、写新缓存或重放到新账号。
- 部分正文失败、历史对账、分支切换、记忆写回、用量记录和 Web 兼容。

## 部署与回退

部署前停止旧版本接受新的聊天 run，完成数据库备份，再使用重新编译的 migrate 工具应用 `0006_chat_run_journal.sql`，然后启动新 API。迁移清单是编译期嵌入；新增迁移后须重新构建 migrate。

该迁移增加 `chat_run_records` / `chat_run_events`，不重写历史消息和用量。回退 API 前先等待运行结束；旧 API 无法接管新 journal 的恢复语义。若最终决定删除新表，会丢失运行/重放恢复证据，因此不能把 drop 表当作自动回退步骤。保留表不会改变旧消息内容。

Web 按同一 SSE 信封消费并由专用 cancel API 发起主动停止；离开页面导致的客户端 transport abort 继续按断线语义处理。iOS 保存正文及去重序号的本地快照，未知归属的旧库仅保留，不自动向新服务器重发。

## 状态转换表

| 触发 | 服务端消息 / run | 客户端与恢复动作 |
| --- | --- | --- |
| 首次接受同键请求 | 用户消息保存；run running | 保存请求意图，等待 message_start |
| 上游正文差量 | 按序写 journal，消息仍 running | 立即追加正文；快照保存正文和 event ID |
| HTTP 断连 / 页面离开 | 原 producer 继续运行 | 保留正文和原请求；恢复仍用同一 key、相同消息 ID |
| 同键请求遇到活跃 owner | 保持 running，返回 run_in_progress | 等待后重放，不发起新模型调用 |
| 正常生成完成 | 消息 complete、usage及done/转录一起提交 | 收到有效 done 后完成；历史与缓存对账 |
| 上游/协议失败 | 保留部分正文，消息 error | error 后仍等待持久化 done；显示失败与重试入口 |
| 执行进程死亡 | 新 owner 从 journal 收尾为 interrupted / incomplete | 同键读取中断结果，不能自动再次付费生成 |
| 用户主动取消 | running 设置 cancel_requested；最终 cancelled | 请求取消与 transport 断开分开；保留正文，终态以服务端为准 |
| 完成后同键重放 | 读取既有转录，不执行模型/计账/记忆写回 | 按原 event ID 去重 |
| 用户明确重试失败回复 | 同一用户消息，新 assistant ID 和新 key | 建立新回复分支，保留旧失败正文 |

发送背压也参与取消检查：客户端长时间不读取时，已保存的下一帧暂存于执行上下文；模型先结束并提交取消终态，随后依原序投递暂存帧和 done。运行锁在数据库提交后释放，不依赖客户端读完响应。完成转录的24h有效期从收尾时开始计算。
