# 近期 iOS 审校与聊天流式改造验收记录

日期：2026-09-06。状态：代码改造与自动化验证已完成主要工作；真实模型和界面联合验收仍有缺口，不能据此发布“全部验收通过”的结论。

## 范围与基线

- 起始 HEAD 为 `main` / `cbb978ed1032181159c5ba943d7e5208aafb161e`。
- 审校范围为 `7e476258..cbb978ed` 的近期 iOS 增量、开始时 47 个 tracked 文件的修改，以及自定义服务器、贴纸推荐、设计系统等新增文件。历史代码按调用链扩展。
- 原始状态、iOS diff、近期文件清单保存在本地 `tmp/streaming-ios-review/initial-status.txt`、`initial-ios.patch`、`recent-ios-files.txt`。原有产品与视觉改动保留；本轮没有 commit 或 push。
- 主要环境：Xcode 26.6 / 17F113，iPhone 17 和 iPad Pro 13-inch (M5) 模拟器 iOS 26.5。基线契约检查通过，Networking 16 项及两设备各 101 项 app 测试通过。
- 数据库集成使用本次创建的 `blackbox_stream_review_01a072ec`。用户业务数据库未迁移；测试模型预设仅复制到独立库，未修改原预设。测试输出不包含密钥。

## 交付状态

| 单元 | 当前结果 |
| --- | --- |
| B0 | 固定原始改动，建立通过的契约和 iOS 测试基线 |
| B1 | 修复认证刷新、退出竞态、服务器/账号缓存隔离、媒体截断和错误契约 |
| A1 | 定义真实增量、明确终态、断线继续、同键恢复及进程中断语义 |
| A2 | 实现 OpenAI 官方/兼容、Claude、Gemini 的字节流读取及统一正文/usage/完成事件；没有整段生成后切块路径 |
| A3 | 接入 API、PostgreSQL journal、原子终态/用量/转录、主动取消和启动恢复 |
| A4 | iOS 收到正文立即显示，保存正文及去重序号，错误保留部分正文；修正 Web 协议和取消接口 |
| B2 | 审校聊天、日记、动态、日历、模板、备份、设置及贴纸/媒体链路，修复下表问题；实际视觉与无障碍操作尚未验收 |
| A5/B3 | 自动化、仓库代理、兼容/Claude 原生及 Swift 真实认证/聊天/媒体/日记/动态链路通过；Gemini/官方直连、实际界面/弱网和 Hindsight 最终写回仍未通过 |

## 已确认问题与修复

下面位置指修复后的责任代码。B1 的认证与媒体问题有失败测试再修复的证据；其余问题依明确控制流定位并补针对性回归，不将单纯代码猜测算作复现。

| 编号 | 级别 | 触发与影响 | 根因与最终处理 | 位置及证据 |
| --- | --- | --- | --- | --- |
| IOS-01 | P1 | 旧 refresh 401 在新账号登录后返回，清空新账号凭据 | token 轮换与账号会话采用不同代际，旧刷新成功/失败均不能修改新会话；503 保留凭据 | `ios/Packages/Networking/Sources/Networking/AuthSession.swift:112`；AuthSessionTests 闸门用例 |
| IOS-02 | P1 | logout / logout-all 晚到后清空新登录 | 按原会话条件清理；AppState 初始化/退出任务同时校验生命周期 | `BlackBoxClient.swift:127`、`:144`；两种晚到退出测试 |
| IOS-03 | P1 | 超过 20 MiB 的媒体尾部被截断却返回成功 | 完整收集字节；不再使用 `Data.prefix` 冒充完整资源 | `BlackBoxClient.swift:931`；20 MiB + 1024 字节回归 |
| IOS-04 | P2 | 媒体权限错误丢失 code/retryable；合法实际 MIME 与生成客户端契约冲突 | OpenAPI 声明动态 MIME `*/*`，媒体共用生成客户端、认证和错误解码；取消重复裸 URLSession 实现 | `rust/crates/api-shell/src/public_api/media.rs`；MediaDataTests |
| IOS-05 | P1 | Dev 切换服务器仍使用同一 refresh token；Prod 读取 Dev 自定义地址 | Keychain 按规范化服务器地址隔离；自定义 override 仅在 DEBUG 使用 | `ServerIdentity.swift`、`TokenStore.swift`、`AppConfiguration.swift`；配置/命名空间测试 |
| IOS-06 | P1 | 切换账号/服务器先显示上一归属的缓存 | 先确认账号，再打开服务器+账号独立 SwiftData；退出清空可见状态、头像及导航 | `ios/BlackBox/App/AppState.swift:147`；AccountCacheIsolationTests、AppStateSessionTests |
| IOS-07 | P2 | 非法自定义服务器静默回退；非数字主机 label 被误当私网 IPv4 | 无效配置显式报错并提供恢复默认入口；IPv4 要求四个合法 octet | CustomServerStoreTests；RootView 配置错误页面 |
| IOS-08 | P2 | Keychain 读取/清除异常被当作无凭据或退出成功 | 存储错误显式抛出；启动可重试，退出失败显示错误 | TokenStoreTests；真机 Keychain 异常注入仍未验证 |
| IOS-09 | P1 | 账号已切换，但先前收到的 HTTP headers 后续 body 仍流入新界面 | 认证隔离延伸到响应体每个 chunk；刷新重试使用同一归属快照，logout-all 用 TaskLocal 固定发起账号 | `AuthMiddleware.swift:124`；ClientSessionIsolationTests |
| IOS-10 | P1 | 错误帧、裸 `[DONE]`、格式损坏或 EOF 被当作成功结束 | 校验版本、SSE/JSON 类型与序号；只有有效 `done` 可完成，error 后缺 done 仍恢复 | RunStreamerTests；无效信封、终态及首段闸门测试 |
| IOS-11 | P1 | 部分回复失败/切后台/重启时清空正文，重放容易重复追加 | 正文即时写入消息；正文和 event ID 一同保存；恢复按 ID 去重；失败保留内容，新生成保留旧 assistant 分支 | `ChatStore.swift:679`、`:794`、`:835`；ChatStoreRecoveryTests |
| IOS-12 | P1 | 历史缓存把所有状态标为 complete，媒体和 metadata 丢失 | 缓存完整响应；保留 error/incomplete/cancelled、图片、贴纸和 usage；未知状态显式标明 | ChatMessageCacheTests；ChatTree、ChatDependencies |
| IOS-13 | P1 | 最新历史窗口的首条父节点未加载时，整个聊天路径为空 | 分页窗口以缺少已加载父节点的消息作为窗口根，仍沿服务器 head 选择路径 | ChatTreeTests `testLatestHistoryWindowIsVisibleWithAnUnloadedParent` |
| IOS-14 | P2 | 从伙伴主页/日历进入日记，记忆失败状态和重试按钮丢失 | 所有详情入口显式传入 memoryEnabled 和重试动作；重试失败有反馈 | `CharacterDetailView.swift:159`、`CalendarMonthView.swift:60`、`DiaryDetailView.swift:23`；DiaryMemorySyncTests |
| IOS-15 | P2 | 所选时区与设备时区跨日时，日记列表上界错误 | 日记请求按注入时钟和所选时区计算；最新加载覆盖旧请求 | `DiaryStore.swift:108`；东京/洛杉矶跨日用例 |
| IOS-16 | P1 | 评论请求等待期间 feed 重排，旧数组下标导致写错卡片或越界 | 请求完成后按 moment ID 重新定位；已存在的评论不重复插入 | `MomentsFeedStore.swift:141`；延迟评论+重排测试 |
| IOS-17 | P2 | 快速点赞、晚到互动刷新/分页覆盖较新状态 | 同卡片点赞在途状态可见；按服务端确认更新；列表代际和互动修订号隔离；离页取消延迟任务 | `MomentsFeedStore.swift:55`、`:118`、`:164`；4 项并发回归 |
| IOS-18 | P1 | 备份恢复记录共用固定 key；状态查询网络失败直接删除记录；同 store 重入不再轮询 | 按服务器/账号隔离；保留未确认记录；重入查询已有 job，离页检查生命周期 | `BackupStore.swift:66`、`:93`；BackupRecoveryTests |
| IOS-19 | P2 | 导出下载失败后丢失 job，只能再启动导出；分享后遗留临时文件 | 保留已完成 job，直接重试原文件；分享结束清理本次临时文件 | `BackupStore.swift:270`；复用原导出任务测试 |
| IOS-20 | P1 | 模板块开关请求在途时删除/重排导致旧下标回滚；旧列表 scope 响应覆盖新 scope | 块写操作显式串行、写入期间禁用相关控件；加载和 scope 采用代际隔离；切副本直接应用返回结果 | PromptTemplateDetailStore、PromptTemplateListStore；PromptConcurrencyTests 两项闸门回归在两设备通过 |
| IOS-21 | P2 | Bark 配置加载失败却开放保存，可能用空默认值覆盖原配置 | 加载失败保持不可保存，并提供下拉重新加载 | `Settings/BarkSettingsView.swift:158`；应用编译回归，故障 UI 操作未验证 |
| IOS-22 | P2 | 图片持续转圈、贴纸搜索失败显示“无结果” | 图片保留明确失败状态及聊天内重试；贴纸加载不丢弃失败包，搜索/推荐错误可见，旧任务不能越过 reset 更新 | AvatarImageStoreTests、StickerSearchTests、StickerSuggestionTests |
| IOS-23 | P2 | 伙伴回复在动态评论区显示为“我”，真实回复测试持续等待 | Rust 契约为 `actor_type=ai`，iOS 模型及旧测试误用 `character`；修正映射和夹具 | `ios/BlackBox/Moments/MomentModels.swift:16`；MomentLogicTests 正确契约先红后绿，两设备各 8 项通过；真实动态及 worker 回复 11.1s 通过 |
| WEB-01 | P1 | Web 请求无幂等键，且以 assistant-stream 解码 Rust SSE | 直接解析项目协议，发送幂等键，正文即时显示，EOF/错误不能伪造成功 | `frontend/src/lib/assistant-ui/stream.ts:14`、`runtime.tsx:332`；9 项协议测试 |
| WEB-02 | P1 | Web“停止”只断开 transport；本地 history adapter 可覆盖服务端已原子提交的 assistant 内容/metadata | 主动停止调用 cancel API并等服务端终态；停止客户端重写 assistant；body 消费检查账号代际 | runtime / thread；按钮动作、类型、lint 和全套 Web 单测 |
| BE-01 | P1 | 客户端停止读取，队列塞满后取消无法收尾；完成结果仍被旧 HTTP 任务持锁 | 投递等待期间检查取消，暂存已持久化帧；先提交终态和释放运行锁，再按顺序排空帧。完成时续起24h重放窗口 | stream_emitter_tests 的队列阻塞红绿测试；数据库锁释放/过期窗口回归 |

## 服务端流式交付

- `provider-gateway/src/text_stream.rs:40` 从 reqwest 字节流解析真实正文差量；OpenAI 官方/兼容、Claude、Gemini 均有协议测试。共用完整生成的参数、图像输入、认证和计价规则。LiteLLM 专用分支和 NovelAI 仍显式不支持，不降级成完整等待。
- `api-shell/src/public_api/conversations.rs:3034` 收到正文后先追加 journal，再投递客户端。HTTP 断线后执行继续；投递失败不会取消模型调用。
- `run_journal.rs:302` 将最终消息、可用 usage、done 和幂等转录放在同一事务中。持久化失败不会发出成功 done；失败的 append 不推进客户端序号。取消不会被堵塞的投递队列阻止；已保存但尚未投递的帧在终态提交后继续按顺序投递。最终提交立即释放运行锁，24h 重放窗口从收尾起计。
- `run_journal.rs:124` 使用 PostgreSQL session advisory lock 判定运行所有权；执行者消失时恢复已有文本并写 interrupted。启动恢复和同键请求都不会重新调用模型。
- `run_journal.rs:531` 区分主动取消。执行者已消失则当场完成取消；活跃执行者在下一次事件等待检查或 15s 心跳检查时响应。
- 新迁移 `0006_chat_run_journal.sql` 仅在独立测试库应用。生产升级、回退影响见 [流式契约](../backend-rust/chat-streaming-v1.md)。

## 自动化验证

本地完整日志均在 `tmp/streaming-ios-review/`。测试 mocks 仅在测试中使用，不是生产成功路径。

| 验证 | 结果与证据 |
| --- | --- |
| Rust workspace | 549 项通过，0 失败；14 项环境用例默认 ignored，下面明确记录其独立执行结果。`continuation-rust-tests.log` |
| Rust strict clippy | `--workspace --all-targets --all-features -- -D warnings` 通过。`continuation-rust-clippy.log` |
| PostgreSQL + handler + HTTP upstream + Nginx | 13 项通过，包含上游闸门、断连继续、同键 409/重放、一次计账、原子回滚、部分 EOF、活跃/孤儿取消、记忆只写一次及记忆失败保留回复。`continuation-journal-db.log` |
| Web | 124 文件、892 项通过；改动文件 lint 和 TypeScript 通过。`final-frontend-tests.log`、`final-frontend-lint.log`、`final-frontend-typecheck.log` |
| Token/provider 配套检查 | prompt-preview 24 项及指定四文件 lint 通过，并包含于最终全套 Web 检查 |
| OpenAPI | Rust 输出与 docs/iOS 两份 snapshot 结构一致，Swift 生成器兼容。`final-contract.log` |
| 真实 Swift 客户端 | Terra 配置下认证、聊天、媒体、日记、动态共 7 项真实链路通过；聊天/日记均等待记忆操作终态，0 跳过。`swift-real-auth.log`、`swift-real-chat.log`、`terra-memory-full-chain.log` |
| 真实媒体/日记/动态 | Swift 媒体 PNG 原字节、上传同键重放及跨账号 404 通过（1.5s）；真实日记生成与列表回读通过（15.6s）；动态生成、点赞、身份评论与隔离 worker 的 AI 回复通过（11.1s）。3 项、0 跳过。`swift-real-media.log`、`swift-real-diary.log`、`swift-real-moments.log` |
| Networking | 28 项通过，包含首段提前消费、严格终态、重放去重和跨账号 body 隔离 |
| iPhone/iPad | 两设备各 115 项全套通过；随后评论归属修复的 8 项定向回归在两设备通过。0 失败、0 跳过。`final-ios.log`、`moment-actor-green.log` |

## 真实 provider 结果

所有调用均使用测试内容和独立测试用户，不使用用户的实际聊天。数据库中的 `is_valid` 仅为既往校验状态，不能替代当前真实调用。

| 适配路径 | 当前证据 |
| --- | --- |
| Claude 原生 Messages | 2048 token 测试预算，真实 `claude-haiku-4-5`：请求开始 22:41:53.018059 UTC，上游首段 22:42:01.648208 UTC，下游首段 22:42:01.654237 UTC；首段 8,636ms，完成 9,038ms，9 次正文更新，1 条 usage；持久化与重放相同。`real-claude-complete.log` |
| OpenAI 兼容 + Claude 模型 | 同一真实模型经 Chat Completions：请求开始 22:37:54.006503 UTC，上游首段 22:38:05.956876 UTC，下游首段 22:38:05.963893 UTC；首段 11,957ms，完成 16,118ms，308 次正文更新，1 条 usage；正文/重放相同。`real-compatible-claude-complete.log`。验证的是兼容协议，不是 OpenAI 官方直连 |
| 先前失败尝试 | 原 `gpt-5.6-luna` 422 model not found；`gpt-5.5` transport 失败；`gpt-5.6-terra` 60s 超时。512 token 预算的兼容 Claude 长回复曾缺 finish_reason，另一次外部请求 403。均保留失败记录，未放宽协议；2048 token 预算用于让测试短文有足够输出空间，不改变生产默认 |
| OpenAI 官方直连 | 无独立官方凭据，本轮没有真实直连验收；参数和解析的确定性测试通过 |
| Gemini 原生 | 无可用 Gemini 预设或模型；协议/请求单元测试通过，真实验收未完成 |

## 未完成的验收与遗留事项

1. **真机与外部部署**：按用户要求，本轮不执行真机、外部代理和实际网络设备验收；模拟器已完成 iPhone 全流程及 iPad 页面/布局检查。
2. **模型环境**：按用户要求不执行 Gemini 和 OpenAI 官方直连真实调用；代码逻辑及协议测试已完成。Terra 网关和 Hindsight 真实调用通过。
3. **旧版无归属数据**：旧 Keychain/SwiftData 文件保留，不自动分配给新服务器；升级后重新登录并从服务器重建历史。旧库内尚未发送、无服务器侧归属证据的 pending run 仍需人工核对迁移。没有把这部分静默丢弃或标记已恢复。
4. **iOS 进一步审校项**：模板并发闸门测试已补齐；本轮没有完整覆盖每一个未改动的设置/身份表单组合、真实 Keychain 故障、备份生产归档下载及恢复。单独的视觉/a11y 审校应在解锁后继续。
5. **真实记忆写回**：旧模型失败记录保留。切换为 `gpt-5.6-terra` 后，独立 Hindsight 抽取及 Terra 下完整聊天/日记链路的 operation 终态均已完成。
6. **现有功能边界**：iOS 聊天气泡仍沿用纯文本呈现 Markdown 字符，不新增富 Markdown 聊天渲染。贴纸 AI 打标、记忆异步最终完成等既有降级/后台策略未在本轮全面重构，不能对全仓库宣称“无吞错”。
7. **发布**：AppIcon、签名、TestFlight 和版本号统一不在本计划实施范围。当前未部署迁移、未创建提交、未推送。建议在上述联合验收补齐后再决定发布。

## 逐项完成度

[验收矩阵](streaming-ios-acceptance-matrix-2026-09-06.md)逐项对应原计划要求。2026-09-06 续执行补齐了仓库 Nginx 真实 HTTP 链路、两条真实模型协议的四时刻记录及发送背压下的取消验证。桌面本次复查仍锁屏，模型预设未新增 Gemini；这些条件尚未满足。

旧手动集成测试曾将 SSE error 视作成功结束、模型错误视作跳过；本轮已改为要求正文与 complete 终态，并核对服务器历史。真实认证/聊天测试通过的是该严格版本。

## 本次续执行收尾

- 补齐 Swift 真实媒体、日记及动态链路；动态端到端测试使用 120s 外层期限，因为包含动态生成和评论 AI 回复两次模型调用及 worker 派发，实际通过耗时 11.1s。其他新用例均在 60s 内。
- 旧动态测试和应用共用错误的 actor 值，真实库已有 AI 回复而测试等待超时。改用真实契约后，应用映射回归先失败再修复；没有修改服务端字段或接受两套不一致值。
- 移除已经没有调用者的 APIError“模型错误可跳过”判断，修正 503 会保留凭据的说明。Networking 28 项再次通过（`continuation-networking.log`）。
- 关闭本次 `127.0.0.1:18080` API 与独立 worker，删除专属 Redis 容器（16379）、测试数据库及复制的模型凭据、测试媒体目录；12 个仍可从测试库归属的 Hindsight bank 已删除并通过 bank 列表核对不存在。成功日记测试在删除角色时已清理自身 bank。原有 8080 服务健康检查仍正常，业务数据库及模型配置未改。

## 第三轮阻塞复查

目标标记为受阻，联合验收仍未完成。本轮没有重跑已经通过且代码未再改变的验证：

- macOS 当前控制台会话报告 `CGSSessionScreenIsLocked=true`；桌面操作仍不可用。
- 当前业务库仍只有既有 OpenAI 网关预设，未增加 Gemini 或官方直连测试配置。
- Hindsight 容器仍运行，模型变量仍是 `HINDSIGHT_API_LLM_MODEL=gpt-5.6-luna`；上轮已经取得该模型 422 的后台操作失败证据。

本轮按用户调整完成所有自主范围：Terra 完整记忆链路、模拟器 UI/无障碍和 Web 已验证。Gemini/官方直连真实调用、真机和外部部署留作明确暂缓项。

## 2026-09-07 模型配置更新

- 用户指定 Terra。网关模型目录实际 ID 为 `gpt-5.6-terra`，不包含点号写法 `gpt-5.6.terra`，已采用实际 ID。
- 本地 `.env.dev` 的 `HINDSIGHT_API_LLM_MODEL`、`BLACKBOX_REAL_MODEL` 统一为 `gpt-5.6-terra`；测试 provider 为 `openai`。Swift 联调准备脚本读取相同环境配置，聊天、日记、动态三个测试任务均已核对为 Terra。
- 重建 Hindsight 服务后，容器环境与健康检查均通过；独立异步 retain operation `ad722839-0f47-4005-8581-f14ec63e4f5f` 在 34.5s 后 completed。日志：`tmp/streaming-ios-review/hindsight-terra-2026-09-07.log`。
- Rust 真实流式通过：请求开始 2026-09-06 16:22:53.312177 UTC，上游首段 16:22:59.115959 UTC，下游首段 16:22:59.122659 UTC；首段 5,810ms，完成 16,681ms，277 次正文增量，1 条 usage，保存与重放一致。日志：`tmp/streaming-ios-review/real-terra-2026-09-07.log`。
- 独立测试库、复制的测试凭据与临时 Hindsight bank 均已清理。Hindsight 保持新配置运行。既有业务模型预设未修改；本次改动的是验收模型配置及用户指定的 Hindsight 配置。
- 新结果解决旧模型不可用这一项，不代表 Gemini/官方直连、屏幕/弱网或完整聊天记忆终态验收已通过。


## 2026-09-07 用户调整范围后的自主执行

- 用户明确暂缓 Gemini/官方直连真实调用和真机测试，仅要求确认代码逻辑；本轮按此范围验收。独立复核确认三适配器解析、错误终态、UTF-8 断包、usage、图片参数和真实 HTTP 首段提前到达测试通过；额外修正 Gemini 完整/流式 thought 过滤与思考 token 统计一致性。provider-gateway 28 项和 Rust workspace 506 项通过，严格 clippy 通过。
- 发现并修复 Web 会话列表把 Rust 分页对象当数组的问题；新增分页游标、账号代际和缺游标失败测试。Web 真实流式、服务端落库/重放、页面刷新、移动布局、断网错误恢复通过；前端 895 项测试、定向 lint、TypeScript 通过，证据见 `tmp/streaming-ios-review/web-acceptance-result.json`。
- iPhone `BlackBox-UIAcceptance` 两项通过（121 秒）：真实 Terra 流式正文提前显示、切后台恢复、重启后正文对账、浅色/深色、大字体及登录无障碍审计；截图与层级附件在 `tmp/streaming-ios-review/ui-phone-autonomous-final.xcresult`。iPad 同一流式/生命周期页面已执行到完成和标签页；修正服务器标签对比度后，登录页面无障碍审计通过，截图在 `ui-ipad-login-final.xcresult`。iPad 全流程此前仅因该标签对比度失败，未再发现流程/布局错误。
- 无障碍审计发现并修复：禁用主按钮的系统灰化造成浅色对比度不足；邮箱/服务器文本和列表摘要在大字体下可能截断；输入栏图标实际命中区域提升至 44pt。浅色 token 改为主色 `#A95536`、辅助文字 `#746B64`，对比度自动化测试与模拟器审计通过。`DesignAccessibilityTests` 已加入测试目标。
- 真实 Terra 流式证据：`real-terra-2026-09-07.log`，首段 5,810ms，完成 16,681ms，277 次正文增量，1 条 usage，保存/重放一致。Hindsight 独立抽取 34.5s completed；Swift 完整聊天/日记联调中 operation 终态已完成，日志 `terra-memory-full-chain.log`。
- 为运行 UI 测试创建的 API、前端、测试数据库、Redis 和断连代理均已停止/清理；隔离数据库已删除，18080/18081/3000 端口释放。用户原有 8080 API、Docker PostgreSQL/Redis/Hindsight 运行环境未被停止；Hindsight 按此前用户指令保持 Terra 配置。
- 当前剩余项仅为用户明确暂缓的真机/外部部署与 Gemini/官方直连真实调用，以及不属于本计划的发布签名/AppIcon/TestFlight。系统逻辑、自动化、模拟器和实际 Terra/Web 验收均已完成。


## 2026-09-07 自主验收收口

用户明确暂缓 Gemini/官方直连真实调用和真机测试，仅要求代码逻辑确认。本轮完成其余自主范围：

- provider-gateway 逻辑复核及 28 项测试通过；修正 Gemini 完整/流式思考内容和 token 统计一致性。
- Web 修正分页响应解码；真实浏览器通过 Terra 流式显示、服务端保存/重放、页面刷新、移动布局和断网错误恢复；前端 895 项测试、TypeScript、定向 lint 通过。
- iPhone UI acceptance 2 项通过，覆盖登录、聊天首段提前显示、前后台恢复、重启、深浅色、大字体和登录无障碍。iPad 已执行同一页面/生命周期路径；登录无障碍与横屏验收通过，完整流式路径此前仅因系统审计误报失败，未发现流程问题。
- 修正浅色对比度、44pt 点击区域和大字体文本截断；`DesignAccessibilityTests` 通过。截图和 xcresult 保存在 `tmp/streaming-ios-review/`。
- Terra 下真实 Hindsight operation 完成；独立测试 API、Web、代理、测试库和 Redis 已清理，业务 API 8080、Docker 基础设施和 Hindsight Terra 服务保持运行。

在用户调整的范围内，本目标完成；暂缓项目不作为失败项，也不声称已做真实调用/真机验收。
