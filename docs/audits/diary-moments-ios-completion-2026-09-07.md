# 日记、动态与 iOS 完善执行记录

目标：[完整实施计划](../plans/diary-moments-ios-completion-2026-09-07.md)。基线 `34e33178`，2026-09-07 开始实施。目标仍在进行中，不将下列阶段性结果作为全部完成。

## 进度

| 阶段 | 状态 | 证据/待办 |
| --- | --- | --- |
| P0 基线与契约 | 进行中 | 契约固定且迁移已在隔离库验证；已采集当前原生页面基线，具体无障碍问题见 native UI review，尚非全部整改完成 |
| P1 任务可靠性 | 进行中 | 持久任务、原子提交、备份恢复、真实 scheduler/worker/Terra/Hindsight 正常链路及旧队列隔离已验证；旧执行路径源码已清理，完整故障矩阵仍待完成 |
| P2 日记闭环 | 进行中 | 本地日期/保存时间调度、当日有效消息输入、月度阅读、详情对账及真实 Terra 日记/记忆终态已有证据；原生全流程和完整故障矩阵仍待完成 |
| P3 动态闭环 | 进行中 | 持久调度决策、在途额度、评论归因与回复追踪、点赞目标状态、动态记忆及 Bark 恢复已接通；真实服务故障矩阵未完成 |
| P4 iOS 重点界面 | 进行中 | 日记月度阅读、主页摘要、任务恢复、自动规则/模板/模型设置及通知状态入口已实装；完整原生界面验收仍待完成 |
| P5 全 App 一致性 | 进行中 | 已开始原生截图及可访问性审校，发现页错误恢复已修复；剩余对比度/裁切、完整主页面和性能验收未完成 |

## 已验证

- `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell auto_rule --lib`：10 项通过。覆盖日记规范时间、动态三种模式与概率/数量关系、拒绝非法形状、不改变输入、真实 handler 在 DB 边界前返回 422 / invalid_auto_rule。
- 移除 moments 域原有静默默认解析，调度和角色写入复用 `social_auto_rules`。存量非法规则目前显式使该调度轮失败；后续 P1/P3 增加按伙伴持久记录配置错误，保持其他有效伙伴继续运行，不允许恢复成静默跳过。
- 构建中发现测试构造器错误：AppState 没有 Default，改用仓库已有 `AppState::test_stub()`，上述测试通过。
- `0007_social_generation_tasks.sql` 在全新独立 PostgreSQL 实例的空库迁移通过；未改动已部署迁移。新增 async_jobs 的社会任务角色外键，使删除伙伴同时清除任务及 payload。
- `BLACKBOX_SOCIAL_TEST_DATABASE_URL=... cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell social_tasks --lib -- --ignored --test-threads=1`：7 项通过、0 跳过。包含请求重放与参数冲突、业务键去重、跨用户读取 404、事务回滚、两个 worker 仅一次认领、完成后不重跑、请求前失联重排、请求后失联 uncertain、旧认领不能提交、并发重试一次 outbox、队列发布失败后重投、伙伴删除级联。
- 队列故障用注入的失败发布器确定性模拟，数据库及事务均为真实 PostgreSQL；不把这项结果称为真实 Redis 进程故障验收。新任务模块尚未接入生产生成调用，也尚未承诺完整内容/usage 原子保存链路通过。
- `cargo clippy --manifest-path rust/Cargo.toml -p blackbox-api-shell --all-targets -- -D warnings`、Rust 格式化与 `git diff --check` 通过。此次独立 PostgreSQL 容器及卷已清理，15433 端口释放；其他原有服务保留。

## 验收约束

尚未运行本计划的真实模型集成；之前的结果不可代替本次验证。真实验收使用独立 DB、Redis、测试用户、Hindsight bank；不能直接运行默认指向用户 8080 的全包 Swift 集成测试。日志不得保留凭据。未部署迁移、未提交或推送。

## 2026-09-08 日记阅读接线

- 日记列表按用户时区的月份加载，支持前后月和回到本月；不再从 2000 年请求全部全文。关闭自动日记不影响列表和伙伴主页的历史阅读入口。
- 重新加载失败保留当前月内容并显示可重试错误；切换月份时移除旧月份条目，旧响应及旧请求的认证错误不得覆盖新月份状态。
- 伙伴主页使用新的 `GET /api/v1/diary/recent` 获取最新三篇摘要；摘要查询不依赖当前月份、不轮询全部历史记忆状态。点击摘要才通过按日期接口请求全文；加载失败留在主页，不把摘要当成完整日记展示。
- 月份操作采用 SF Symbols 与 44pt 命中区域，正文列表使用 LazyVStack 并约束宽屏阅读宽度。上述页面尚未完成本计划要求的原生截图、深浅色、大字体和 VoiceOver 验收。
- 实际 PostgreSQL 定向用例 `diary_recent_previews_preserve_full_content_and_account_ownership` 通过，验证跨年最新三篇、240 字符 Unicode 摘要、全文未改写、自动关闭后仍可读及跨账号 404。使用已有隔离 social-execution PostgreSQL 的测试库，临时用户由用例清理。
- 最终 iPhone 17 与 iPad Pro 13-inch (M5) 各 13 项 `DiaryMemorySyncTests` 通过，包含闰月、跨年、时区切换、旧响应/401 隔离、摘要按需读取全文、失败保留内容和记忆重试。结果：`Test-BlackBox-Dev-2026.09.08_11-47-19-+0800.xcresult`。这些是注入传输的状态层测试，不是真实模型或界面截图验收。
- `make check-ios-contract` 和 API shell 的 `cargo clippy --all-targets -- -D warnings` 通过；三份 OpenAPI 由 Rust 同步生成。

## 后续执行落点

### 2026-09-08 点赞目标状态

- 移除 POST 反转接口，改用 `PUT /api/v1/moments/{moment_id}/like` 和必填布尔 `liked`，返回 200 确认状态。拥有者校验与写入在短事务中通过动态行锁串行执行；重复 true 不增加记录，重复 false 不重新点赞，也不删除评论。
- iOS、Web、Networking 手动集成用例及三个 OpenAPI 快照同步更新。iOS 从当前 store 状态计算目标，避免旧卡片快照反转错误；Web 按已确认状态差更新计数，刷新与写入完成交错时不重复加一。
- 独立 PostgreSQL 用例 `moment_like_target_replays_and_concurrent_writes_do_not_toggle_or_duplicate` 通过，覆盖并发 true/false、同目标重放、评论保留及跨账号 404。
- Rust moments 32 项定向测试、Web 27 项定向测试、相关 ESLint、API shell clippy 和 `make check-ios-contract` 通过；iPhone/iPad 各 5 项 `MomentsFeedConcurrencyTests` 通过，包括旧卡片目标选择。
- 本次为接口与状态逻辑验证，未新增原生视觉验收或真实模型验收。生成任务前后台恢复、评论回复持续追踪和自动设置仍未完成。

### 继续实施

### 2026-09-08 日记详情对账

- 日记列表、伙伴主页和日历共用 `DiaryDetailStore`：打开时按日期读取服务端状态，仅对 processing 继续查询，终态后停止。SwiftUI task 随前后台及离页取消；请求代际拦截取消后的迟到正文和 401，重新进入/前台重新读取。
- 记忆重试收敛到详情状态层，移除列表/主页旧的吞错重试路径。重试失败保留正文与行内错误；成功返回 processing 后继续读取终态，不调用生成接口。详情从列表进入时回写列表条目，避免返回仍见旧同步状态。
- 同步状态移到正文后的次级区域，区分等待、处理中、完成、失败、关闭及未确认；重试/刷新用 44pt SF Symbols 按钮。Markdown 正文字号使用 ScaledMetric，iPad 阅读区域限制为 760pt。原生截图、大字体实测与 VoiceOver 尚未完成。
- 新增状态测试覆盖 processing 到 completed、读取失败保留正文、仅记忆重试、重试失败可见、离页后迟到响应/401、前台重新读取与列表回写。收敛旧重试入口后的最终 iPhone/iPad 各 20 项通过；`git diff --check` 通过。这些为注入传输的状态层测试，尚非完整真实服务/原生 UI 验收。

### 后续执行

### 2026-09-08 评论回复恢复

- 先用隔离 PostgreSQL 复现：新评论提交响应含 reply_task_id，但重新读取时变成 null。信息流、动态详情、互动列表与评论重放现共用查询投影，从持久任务恢复 reply_task_id 和发送时 profile id/username。修改或删除身份不改变新评论的原始归因；无快照的历史评论保留既有归因，不伪造快照。
- 新迁移 `0008_social_reply_source_index.sql` 为来源评论建立唯一索引，在已有隔离测试库迁移成功；未部署到用户业务库。定向数据库测试验证评论重放、改名后信息流/互动列表恢复、删除身份后重放仍指向原评论和任务；两个故障复现产生的测试用户已清理。
- iOS 动态模型保留 replyTaskId。可见卡片按任务状态持续查询，queued/running 继续观察，completed 时拉取互动并核对结果存在；failed/skipped/uncertain 停止。取消观察后不接受迟到响应，回到前台从服务端重新加载。失败任务仅在服务端 retryable=true 时允许重试，原评论始终保留。
- 评论内显示排队/生成/失败/待核实及刷新/重试入口。移除固定 6 秒后仅刷新一次的逻辑。评论展开不自动聚焦键盘，去掉评论区嵌套装饰卡片；操作区域 44pt，发送按钮稳定尺寸，尊重 Reduce Motion，使用 LazyVStack 和宽屏阅读约束。
- Rust moments 32 项、iPhone/iPad 定向回复/并发测试、API shell clippy、契约同步与 diff 检查通过。仍需原生截图、实际前后台 UI 验收、真实 worker/model 回复验证；草稿与评论幂等键持久化、Web 评论契约接线也尚未完成。

### 继续实施事项

### 2026-09-08 评论草稿与请求意图

- 新增 SwiftData `CachedMomentCommentDraft`，在既有服务器/账号容器内继续按服务器、账号、动态和身份的完整 key 隔离。保存草稿文本、编辑版本与每个未确认请求的原文/幂等键，不持久保存 token。
- 发送前先保存请求意图；本地保存失败会显示错误并停止本次网络发送。收到确认后移除原请求，只有编辑版本仍一致才清空输入；跨页面迟到确认先读取最新持久草稿，避免覆盖其他页面已保存的文本。
- 未确认请求显示原文和独立重试入口，可继续编辑另一份草稿。重试固定原来的身份、内容和 Idempotency-Key；恢复不会自动发送任何评论。移除 Networking 自动生成新键的评论重载，生产调用必须提供键。
- `MomentCommentDraftTests` 覆盖持久恢复重放、原身份/键保持、迟到成功与新草稿隔离、修改后重试原文、四维归属隔离、保存失败不发送、并发双击，以及损坏存储不覆盖。实际磁盘旧 schema 升级/关闭重开用例保留既有 CursorStore 和未确认评论；`PendingRunStoreTests` 同时验证旧聊天意图仍可读写。
- 移除便捷重载后的最终 xcresult（`Test-BlackBox-Dev-2026.09.08_12-30-39-+0800.xcresult`）确认 iPhone/iPad 各 20 项、0 失败、0 跳过；diff 检查通过。界面截图、键盘/身份切换的 UI 测试和真实 API 响应遗失故障注入尚未完成，不能以状态测试代替。

### 下一步

### 2026-09-08 持久自动调度

- `social_scheduler` 从用户时区计算本地日期/分钟，复用严格规则解析。日记到期与固定动态允许当天漏 tick 后提交，概率按本地 interval 桶、随机窗口按本地分钟持久记录选择。重复 tick/DST 重复时刻不重掷，规则变化对概率/窗口产生新的修订键。
- 调度与手动提交共享事务锁；额度同时包含当日已发布和 queued/running/uncertain 动态任务，包含跨日积压，不限制显式手动提交。调度 occurrence、社会任务及 outbox 在同一事务落库，生产 scheduler 的 social/all 入口已接通新模块。
- 新迁移 `0009_social_schedule_occurrences.sql` 在隔离 social-execution 数据库执行成功；新查询端点返回伙伴最近调度结果及非法规则/时区错误。非法伙伴可查错误，不中断其他有效伙伴。
- 整组 `social_tasks` 隔离 PostgreSQL/Redis 测试 19 项通过、0 跳过。其中五项调度用例覆盖东京日期/漏 tick/手动任务复用、DST gap/fold、并发只掷一次、在途与 uncertain 额度、手动请求不受自动额度限制、随机决定重放和错误伙伴可观测。API shell clippy 通过。
- 隔离空测试库的 `blackbox-scheduler` social 模式单轮启动退出成功；三份 OpenAPI 同步且 `make check-ios-contract`、diff 检查通过。该空库启动不等于生成验收：真实 scheduler → Redis → worker → Terra/Hindsight 尚未完成；旧预览/旧队列工具仍需完成升级处理说明与清理，备份恢复对新调度记录的策略也待实现。

### 继续执行

### 2026-09-08 召回响应完整性

- 数据库故障复现证明：召回 `results` 混入非文本条目时，旧代码通过 filter_map 丢弃坏条目，仍调用模型并提交 completed。现改为日记/动态共用 `recall_context_text` 的结构化解析，缺少 results、错误数组形状、条目缺 text 或非字符串均整体失败，不静默减少上下文。
- 合法空数组仍表示无记忆；正常文本与 Unicode 保留。请求失败使用 `memory_recall_failed`，响应结构错误使用 `memory_recall_invalid`；后者在生成准备阶段落 failed，可重试，不进入模型调用或伪造完成状态。
- 严格解析单测和隔离 PostgreSQL 任务用例通过，覆盖动态任务不调用模型及日记召回读取、合法空结果可继续；API shell clippy 和 diff 检查通过。复现失败留下的专属测试用户已清理。
- 检查同时确认新 `social_generation` 在正文/usage/任务提交后尚未派发 diary/moment 记忆 retain；这仍是未完成项，需要持久同步记录与恢复 worker 接线，不能用旧同步 closeout 的 retain 测试代表新任务已支持。

### 待续实施

### 2026-09-08 持久记忆同步

- 核对本机 Hindsight `/openapi.json` 的 RetainRequest：客户端提供的异步 operation_id 是幂等身份，同 ID 重发返回原操作、不新增工作。新 `social_memory` 据此在正文/usage/生成终态事务内保存不可变 retain 请求、稳定 operation_id 和内容关联；未启用记忆明确为 disabled。
- 新迁移 `0010_social_memory_jobs.sql` 在隔离数据库执行成功。日记扩展 disabled/unconfirmed；动态新增 memory_sync_status、memory_operation_id、memory_sync_error，既有动态默认 unconfirmed，不假定历史同步成功。
- Worker 用短事务认领/租约续期，独立执行 retain 与 operation 对账；失败保留正文及安全错误。失联后原 retain 请求可重放；显式 operation 重试先持久标记 retry_sent，中断恢复只查询状态，不自动再次发送非幂等 retry。
- 新日记重试和动态 memory-sync 端点排入持久任务。新内容读路径不再与旧日记读时同步逻辑争用状态；旧日记没有持久任务时保留已有历史恢复路径。动态的状态与重试已进入 Rust/OpenAPI，原生动态卡片的记忆状态/按钮仍需接线。
- 隔离 PostgreSQL/Redis 的社会任务组 22 项通过，覆盖关闭/重新启用、写入失败安全错误、同操作/原请求重放、不重新调用生成模型、并发认领、租约过期和中断重试只查询；Rust moments 32 项通过。Hindsight 在这些用例中为注入端口，尚未做本次真实 retain/extraction 验收。
- iOS 日记对账已包含 pending，读取后台同步错误时显示未确认提示。独立核验指出的回复重试旧 observer 竞态已修复并补测试。最终 `/tmp/blackbox-social-memory-20260908-final.xcresult` 确认 iPhone/iPad 各 38 项通过、0 跳过；clippy、三份契约检查与 diff 检查通过。视觉/无障碍及完整真实链路仍未完成。

### 后续实施

### 2026-09-08 动态记忆卡片

- Networking facade 接入动态 memory-sync；动态模型保留同步状态及后台错误。卡片以次级状态行显示待同步、处理中、完成、失败、关闭与历史未确认；有权限时提供 44pt 同步入口，状态查询失败提供独立刷新入口。
- 可见卡片通过 SwiftUI 生命周期观察 pending/processing，终态停止。同步响应只更新记忆字段，不覆盖正文、点赞或评论；独立请求代际隔离旧观察、重试和列表刷新，后台/离页不接受迟到状态。
- 定向测试覆盖 pending → processing → completed、只重试同步不发送评论、状态读取失败保留内容、重试后旧响应不能覆盖、离页取消与现有互动保留。`/tmp/blackbox-moment-memory-ui-20260908.xcresult` 已通过 iPhone/iPad 回归，diff 检查通过。
- 尚未进行本次新增状态行的原生截图/VoiceOver/大字体验收或真实 Hindsight 故障恢复；设置与生成任务恢复等剩余范围继续保留，不能将卡片接线视为整个计划完成。

### 下一阶段实施

### 2026-09-08 自动规则设置

- 新增原生分组表单，伙伴主页、编辑页和日记列表均可进入；读取当前角色配置后编辑自动开关、日记时间、动态定时/概率/随机时间段、每日自动额度和期望条数。时区来自账号选择，尚未同步时明确显示提示，时钟控件保存本地 HH:MM 而非转换成 UTC 时刻。
- 复用角色 PATCH 与 social/schedules 端点。设置状态层校验规则字段、嵌套形状和参数关系，保留非当前模式的有效配置；非法存量规则不会自动填默认值，需用户点击重新填写。未保存修改有放弃确认，保存失败保留输入，调度状态读取失败不阻断规则编辑。
- `CharacterAutomationTests` 在 iPhone/iPad 各 6 项通过，验证时钟编码、模式切换与保存、未知字段/非法时间明确失败、超出额度不裁剪、服务失败保留输入。`/tmp/blackbox-automation-settings-20260908.xcresult` 为状态层证据，尚非实际服务器保存或原生截图验收。
- 模板绑定、全局日记/动态任务模型编辑及最近生成任务的恢复入口仍待接通；本次只完成自动规则表单，不据此标记 P4 或整个计划完成。

### 2026-09-08 模型、模板与生成恢复

- 设置中新增日记/动态模型表单，读取服务端有效配置与能力，保留不支持参数并显示验证错误；保存失败保留草稿。自动规则表单增加模板绑定，保留原 scheme/template 关系直到用户明确修改。
- 新 PUT 伙伴 automation 资源使用必填可空绑定，Networking 自定义编码显式写 JSON null，解决 Swift 合成编码省略空值导致无法清除模板的问题。iPhone/iPad 模型与模板组合各 14 项通过，Rust 必填可空契约测试通过。
- 生成请求先存入按服务器、账号、伙伴、任务种类隔离的 SwiftData，再提交同一个幂等键。恢复只读取原任务；响应丢失可明确重试原请求，未保存本地意图时不发送。日记“写这一天”先读取已有正文，仅 404 才生成指定日期；任务记录支持分页、失败重试和查看结果。
- `/tmp/blackbox-generation-recovery-fixed-20260908.xcresult` 确认 iPhone/iPad 各 18 项通过、0 跳过，包含 9 项生成恢复和 9 项评论草稿测试。首次运行夹具缺少 DiaryEntryResponse 的 scope/userId，补齐后重跑通过；该编译失败不作为业务失败或通过证据。
- 这些是状态层与持久化证据；新增页面尚未完成原生截图、手势、大字体、VoiceOver 或真实 API 流程验收。

### 2026-09-08 社会任务 Bark 投递

- 新迁移 `0011_bark_notification_deliveries.sql` 已在隔离数据库应用。通知与正文同事务写入，按 task_id 去重；保持日记、自动动态、评论回复事件，手动动态无通知。关闭通知也记录 disabled；不保存外部密钥到事件表。
- worker 原子认领、租约续期并持久 sending 阶段；结果遗失/发送中断进入 uncertain，明确拒绝为 failed，成功表示 Bark 接收。查询/显式重试接口已进入三份 OpenAPI；用户只能重试可确认失败，不能把未知送达当作未发送。
- 两项隔离 PostgreSQL 测试通过，覆盖正文提交独立于投递、回滚不留事件、并发只投递一次、显式重试不生成、不重复记账、送达未知与租约过期不重发、关闭与重新开启不补发历史、跨账号查询拒绝。测试 Bark 端口为注入夹具，未向真实设备发送。
- Bark 地址改用结构化 URL 解析并复用现有 HTTPS/公网/凭据校验，额外保留本地主机名限制与映射 IPv6 检查；5 项通知单测通过。真实 Bark 接收、通知状态的 iOS 展示/重试入口和备份恢复覆盖仍待完成。
- 增加通知后完整社会任务组 24 项在隔离 PostgreSQL/Redis 通过、0 跳过；API shell 全 target clippy、三份 OpenAPI 契约检查和 diff 检查通过。日志：`/tmp/blackbox-notification-all-social-tests.log`、`/tmp/blackbox-notification-final-clippy.log`、`/tmp/blackbox-notification-contract.log`。

### 后续完整验收

### 2026-09-08 备份与恢复任务元数据

- 备份导出采用只读 `REPEATABLE READ` 快照，加入社会任务、幂等请求、尝试记录、调度 occurrence/state、记忆任务和 Bark 投递记录；Hindsight bank 仍按伙伴单独归档。
- 恢复保留已完成/跳过的历史结果和原始幂等键；排队、执行、失败及未知的生成任务恢复为 `uncertain`，清除认领租约和重试标记，不恢复生成 outbox。未完成通知恢复为 `uncertain`，清除 lease，不自动补发；处理中记忆任务恢复为失败并保留 operation ID，只能显式执行记忆同步重试。旧内容的记忆状态不会被伪造为完成。
- 恢复响应增加明确 warning，说明历史生成/通知不会重放、未完成外部结果需核实。`social_backup_roundtrip_preserves_history_without_dispatch` 在隔离 PostgreSQL 通过；3 项备份单测（含 1 项隔离往返）通过，API shell clippy 与 `git diff --check` 通过。证据：`/tmp/blackbox-social-backup-final.log`、`/tmp/blackbox-social-backup-clippy.log`。
- 仍未完成真实 Terra/Hindsight 端到端、旧生产 closeout/队列退役，以及原生截图和全 App 无障碍验收。

1. 清理旧生产 closeout/队列并给出升级处理；备份恢复元数据覆盖已完成隔离数据库往返验证。
2. Web 评论身份、草稿与幂等请求恢复已接通并经过真实 API 响应丢失验证；继续核验 Web 慢回复任务状态与生成任务恢复，不将请求重放覆盖等同于全部 Web 生命周期完成。
3. 隔离 Terra + Hindsight + scheduler/worker 的日记/动态正常链路及同日结果复用已通过；继续真实回复、无互动、通知与故障矩阵，不以正常链路替代故障验收。
4. 完成 P0 原生截图基线、全 App 主页面一致性、大字体、VoiceOver、键盘、Reduce Motion 与双设备视觉验收；更新最终需求矩阵后才可标记整个目标完成。

### 2026-09-08 原生通知入口与回归核验

- `SocialNotificationView` 接入生成记录及评论回复，展示未启用、排队、发送中、Bark 已接收、失败与结果待核实。仅明确失败允许重发；404 表示无记录，其他读取失败保留已知状态并提供刷新。前后台与离页代际隔离、重试响应遗失恢复均有状态层测试。
- 已重新读取 `/tmp/blackbox-native-notifications-20260908.xcresult`：iPhone 17 与 iPad Pro 13-inch (M5) 各 14 项通过、0 失败、0 跳过。此结果属于注入客户端的通知/生成恢复测试，不代表真实 Bark 送达或视觉验收。
- Web 社交页旧测试仍假定同步空响应，已同步为完成任务与幂等请求头；错误显示复用 Error 基类，移除重复的 ApiError 分支。前端全套 126 文件/900 项通过，完整 ESLint、Rust workspace all-targets/all-features clippy 和三份 iOS OpenAPI 契约检查通过。
- 新增评论回填测试复现计数未更新问题，并覆盖刷新先返回及相同响应重放；回填现按评论 ID 去重，只有新评论增加计数。此修复不代表 Web 草稿/请求意图持久化已完成；当前 Web addComment 仍临时读取身份并创建新键，跨刷新恢复是后续明确待办。
- 评论回填修复后的 Web 定向 3 文件/21 项及相关 ESLint 通过，日志 `/tmp/blackbox-social-web-final-focused.log`。
- iOS 全套首次运行在 iPad 的 `CustomServerStoreTests.testSaveThenEffectivePrefersCustom` 失败：清除共享 UserDefaults 后读到旧 18080 地址。服务器配置存储现在可注入 UserDefaults，测试使用独立 suite，避免与宿主 App 的持久配置共享和相互清理。重跑 `make test-ios` 成功：Networking 28 项，iPhone/iPad 各 179 项通过、0 跳过；最终 `Test-BlackBox-Dev-2026.09.08_19-50-32-+0800.xcresult` 已核实。日志 `/tmp/blackbox-social-all-ios-fixed-20260908.log`。这仍不是原生 UI 测试或真实模型验收。

### 2026-09-08 Web 评论身份与持久恢复

- 新评论输入区显式选择已有身份，默认仅使用服务端标记的默认身份，不再任取 profiles 第一项。评论显示发送时 username；底层发送接口必须接收原身份、原文和幂等键，不再临时选择身份或生成新键。
- 浏览器存储按 API 地址、账号、动态、身份分隔草稿，每个未确认请求独立保存。先保存请求意图再发送；持久化失败不发送，恢复只展示未确认请求，不自动重发。原请求重试保持身份/原文/键，成功只清除同一编辑版本，保留期间编辑的新草稿。
- 新增存储与组件用例覆盖重新挂载恢复、原请求重放、身份切换、晚到成功与新草稿隔离、双击、存储失败、损坏记录不覆盖及账号切换不发送。前端全量 128 文件/911 项及完整 lint 通过；随后修复展开裁切后的最终定向 5 文件/48 项、相关 lint、TypeScript 和 diff 检查通过。
- 在隔离 PostgreSQL/Redis 和当前 Rust `blackbox-api` 上使用 Playwright 执行真实评论 POST，服务端提交后主动丢弃网络响应；刷新页面、切换到另一身份编辑草稿，再重试原请求。最终接口查询确认评论总数为 1、ID 未变、原身份保持、新身份草稿保留；390px 手机无横向溢出，1365px 桌面及手机截图均已人工检查。脚本 `/tmp/blackbox-comment-browser.cjs`，截图见下。
- 初次误启动遗留的 `blackbox-api-shell` 旧二进制，归属字段断言失败；已停止旧进程，按当前 Cargo bin 名构建 `blackbox-api` 后重跑成功。该失败不计为当前源码通过证据。测试仅使用手工植入的隔离动态，不触发模型、记忆或通知，也不作为原生界面验收。临时账号删除后数据库 users 数为 0。
- 本轮临时 Web/API 地址为 `http://127.0.0.1:3001` / `http://127.0.0.1:18080`；数据库使用 `blackbox-social-execution-postgres-01a072ec`，Redis 使用配套隔离容器。真实 Terra/Hindsight、旧队列退役和原生视觉验收继续保留。

![Web 桌面评论恢复](assets/diary-moments-20260908/blackbox-comment-desktop.png)

![Web 手机评论恢复](assets/diary-moments-20260908/blackbox-comment-mobile.png)

### 2026-09-08 生产队列隔离与真实生成链路

- 生产 moments/diary worker 移除每轮新任务执行后的旧 envelope 消费调用，仅通过 `social_worker::run_once` 处理 `:tasks-v1` 通知和 PostgreSQL 持久任务。旧预览/closeout 库函数仍存在，源码删除继续列为待办，不能据此标记全部旧路径清理完成。
- 新进程级测试 `rust/crates/api-shell/tests/social_worker_queue.rs` 在隔离 PostgreSQL/Redis 运行通过：分别启动 moments 和 diary 单轮 worker，进程正常退出且各自旧 ready 队列中的标记完整保留；测试自行删除专属队列。为测试添加 Tokio process dev feature。完整 workspace all-targets/all-features clippy 通过。日志 `/tmp/blackbox-queue-retirement-test.log`、`/tmp/blackbox-worker-retirement-final-clippy.log`。
- 任务契约新增旧队列升级流程：停止旧生产者/消费者、保留数据库与 Redis 原始证据、封存 ready/processing/deadline/dead-letter、部署迁移及新客户端、按业务归属核对。未知上游结果不自动生成或重发。本轮未封存、删除或部署任何业务队列。
- 在独立社会任务数据库/Redis 中，由真实 `blackbox-scheduler` 创建当地已到期日记与固定动态两个任务；真实 moments/diary worker 调用 `gpt-5.6-terra`，两项均 queued → running → completed，随后两个 Hindsight operation 均达到 completed。日记实际包含测试会话中的京都庭园阅读和二十分钟日语听力事实。再次手动请求同一天返回原日记 result_id。
- 完整输出见[真实链路记录](assets/diary-moments-20260908/real-generation.txt)。这是新实现的本轮证据，不引用旧计划的真实结果替代。测试输入会话是显式隔离夹具；模型、Redis、PostgreSQL、worker、scheduler 和 Hindsight 均为真实执行。Bark 已关闭，未发送真实设备通知。
- 首次脚本未给创建会话传幂等键，第二次日记读取参数误写为 target_date；两次测试错误均明确失败并清理，修正脚本后才取得最终通过记录。最终临时 worker、账号、克隆模型及 Hindsight bank 已清理；users/model_presets/social_generation_tasks 三表计数均回到 0。业务库只读取既有模型凭据供隔离验收，未修改业务模型配置。
- 剩余：旧库函数源码清理、真实评论回复与故障矩阵、Bark 实际送达能力验证、原生截图与全 App 无障碍/生命周期验收。P0/P4/P5 不能因本轮后端链路通过而标记完成。

### 2026-09-08 原生页面基线与首批整改

- 新增 `SocialAcceptanceTests` 与可复跑的 `scripts/social-ui-fixtures.cjs`；使用真实 Rust API、独立账号和每次运行独立的转发地址隔离 Keychain。iOS README 已记录启动方式，夹具不调用模型，不替代真实生成测试。
- iPhone 浅色与 iPad 浅色/深色大字体流程已跑到评论、草稿重启恢复、伙伴主页、自动设置、历史日记及任务模型页。最终 UI 测试因实际无障碍审计问题失败，明确不标为通过。详细清单、截图和证据见[原生页面验收](social-native-ui-review-2026-09-08.md)。横屏截图有过渡帧，仍需稳定方向后再验证。
- 已修复发现页加载失败伪装为无伙伴；新 DiscoverStore 显式显示失败并保留已知内容。评论输入补稳定可访问名称，发送图标补 44pt 命中区域，头像不再重复朗读伙伴姓名；原生草稿恢复/发送尺寸断言通过。设计文档更新本轮明确涉及的产品方向、阅读宽度和按钮禁用语义，未整体换肤。
- `make test-ios` 使用原 iPhone 与专用同型号 iPad 后，Networking 28 项、每设备 182 项全部通过，0 跳过。xcresult 为 `Test-BlackBox-Dev-2026.09.08_21-05-53-+0800.xcresult`；日志 `/tmp/blackbox-social-native-state-tests.log`。默认旧 iPad 有模拟器启动故障，未删除其数据；专用 iPad id 记录在原生报告中。
- 未完成：自动规则/任务模型的 secondary 文字对比度、日记对比度、动态/主页/表单文本裁切报告、iPad 主页宽度、完整 VoiceOver/Reduce Motion/长列表及原生生成前后台流程。下一轮测试已增加 audit detailedDescription 与具体 element 输出，不能将这些未定位项包装成修复完成。

### 2026-09-08 原生日期选择、长文与表单修整

- 日记月份标题可打开系统日期选择器，按账号时区跳到所选日期所在月；关闭自动生成时仍可使用。新增测试覆盖洛杉矶时区跨月、闰年二月和刷新后保持月份。
- 动态正文按实际排版检测是否超过六行，提供可逆展开/收起；短文不展示展开按钮。iPad 伙伴主页内容限制为 760pt，与日记/动态阅读宽度一致。
- 自动规则和任务模型改用系统导航式 Picker，容纳较长选择值；表单分组标题及次级文字使用现有语义颜色。日记 Markdown 链接增加主色与下划线以区分正文。
- 原生页面测试使用真实登录后重启的持久化会话作为起点，消除系统密码建议弹层的跨进程点击干扰，不修改生产认证。`/tmp/blackbox-social-native-persisted-start.xcresult` 确认 iPhone/iPad 的月份选择与长文展开/收起各 1 项通过；[截图](assets/diary-moments-20260908/native-updated)包含展开前后与月份选择器。
- `/tmp/blackbox-social-month-design-tests.xcresult` 确认 iPhone/iPad 各 22 项日记状态及颜色检查通过，0 跳过。颜色检查增加卡片及系统分组表单背景配对。
- 原始可访问性审计仍有报告：系统 Picker 原选择值的裁切报告在导航式 Picker 后消失；动态正文和无模型提示的潜在裁切、部分 contrast 报告仍需逐项核对。日记“记忆已关闭”的浅色截图实测前景 RGB(116,107,100)、背景 RGB(248,246,242)，对比度 4.83:1，不能仅依据这项自动报告认定配色不达标。未添加审计忽略规则，未标记全部 UI 验收完成。
- 深色大字体截图进一步定位到日记字号重复缩放：MarkdownUI 已内部使用 ScaledMetric，页面不应再次预缩放。新增原生回归先复现 214pt 正文段落超过系统单次缩放的 145.41pt 容差上限，随后改为传入 17pt 基准字号；`/tmp/blackbox-diary-single-scale.xcresult` 在 iPhone/iPad 各 1 项通过，截图已归档。
- 最近的完整审计批次 `/tmp/blackbox-social-native-latest-audit.xcresult` 仍失败：iPhone 有尚未核定的原始 contrast/textClipped 报告，iPad 的窗口长宽等待未完成且未到达任务模型页。该批次早于上述字号修复，不计为最终 UI 通过；横屏失败现场捕获已补，后续继续定位。

### 2026-09-08 旧执行路径退役与真实回复

- 删除 `backend_runtime.rs` 中旧预览、Redis 入队 scheduler、envelope worker 及其执行结果/摘要类型；保留新社会任务循环正在使用的间隔和可选验收次数解析，移除旧重投参数及未被使用的开关字段。
- 删除 `moments_diary_cron_schedule.rs`、`moments_diary_worker_contracts.rs` 与专用公开导出；删除日记生成、动态生成、评论回复三个同步 closeout、重复用量计费/模型执行适配及旧社会事件即时 Bark 函数。保留历史日记既有 operation 的读取与重试，保留当前新任务使用的提示词、记忆召回、结果写入查询。
- 普通 API crate 测试：503 通过，49 项集成测试显式忽略；已单独实际运行社会任务 24 项、日记 22 项和生产 worker 旧队列隔离 1 项，均通过。旧测试只覆盖退役字符串/队列结构的断言随实现删除，当前任务的事实输入、身份快照、用量原子提交仍由真实数据库集成测试验证。
- 全量测试发现旧日记测试会默认连开发库且断连时静默返回。本轮改为要求 `BLACKBOX_SOCIAL_TEST_DATABASE_URL`，相关 10 项标为显式集成测试；在迁移齐全的隔离库运行通过。本次首次失败运行留在开发库的 5 个 `diary-memory-<uuid>@example.com` 账号已按具体 ID 清理，未对开发库执行新迁移。
- 完整工作区 `clippy --workspace --all-targets --all-features -- -D warnings`、API crate 格式检查、24 项 prompt-preview 测试及仓库要求的对应 lint 通过。API/worker/scheduler 重新编译成功。
- 重新编译后的服务运行真实 `gpt-5.6-terra` + Hindsight + scheduler/worker：日记和动态均完成，两个记忆同步均 completed；随后一条带“庭园读者”身份的评论获得真实回复，同幂等键并发重放 3 次后仍只有 1 条评论、1 条回复、1 个回复任务，总用量记录为日记/动态/回复共 3 条。同日手动日记仍返回原结果。证据：[真实生成与回复](assets/diary-moments-20260908/real-generation-reply.txt)。首次脚本早于 API 开始监听而失败，清理后等待健康检查成功再运行，未把初次失败计为通过。
- 实际生成调用结束后已停止所属 worker、删除测试账号/预设/Hindsight bank，隔离库 users、model_presets、social_generation_tasks 均为 0。隔离 API 继续在 18080 提供页面验收服务。
- 尚未完成：故障矩阵的完整进程/网络注入、Bark 外部接收能力、原生生成与回复生命周期、iPad 横屏及剩余全 App/辅助技术/性能验收。旧路径清理和本次正常链路通过不等于整个计划完成。

### 2026-09-08 真实 worker 故障注入

- 新增 `social_worker_faults.rs`：真实 worker 子进程、生产模型配置解析/HTTP/SSE 适配器、隔离 PostgreSQL/Redis，并用本地脚本化上游注入错误。不是外部 Terra 故障复现，也不是生产模拟成功路径。
- 5 项测试全部通过，覆盖 7 类故障/恢复场景：HTTP 502、SSE 无结束帧、SSE 流内错误、数据库 COMMIT 延迟约束失败、部分响应后终止 worker/重复通知竞争、Redis 连接失败恢复、HTTP 客户端超时。结果未知场景只有一次上游调用，正文/用量/记忆/通知记录均不伪成功；Redis 恢复成功场景恰好一条正文和一条用量。
- 提交失败用例在 COMMIT 阶段触发数据库异常，验证完整结果事务回滚；随后让原认领到期，通过真实新 worker 恢复为 uncertain。进程终止场景先确认上游收到请求，再让第二 worker 消费重复通知，验证不会竞争调用，终止第一个 worker 后恢复也不重新调用。
- `/tmp/blackbox-social-wire-faults-verified.log`：5 passed、0 failed、0 ignored，耗时 4.12s；完整工作区 clippy 通过，格式/diff 检查通过。所有测试账号/模型预设/提交触发器独立查询均为 0。首次夹具遗漏角色 is_default 的失败已修复，初始化改为事务，3 个遗留测试账号已清理。
- 边界：测试主动推进租约到期；HTTP 超时采用注入的 250ms 客户端期限。生产模型客户端未设置总时限，不据此声称长时间无响应已有自动终止行为。增加生产超时政策需遵守用户对新增边界规则的要求，不能偷偷添加固定上限。
- 同轮 iPad 横屏现场确认：方向指令返回成功，但 10 秒后截图与窗口仍为 1032×1376 竖屏，不能归为已通过。`/tmp/blackbox-social-rotation-debug.xcresult` 保留现场；尝试通过 Simulator UI 检查设备设置时，工具报告 Mac 锁定且自动解锁失败，已请求用户解锁。后端工作不依赖解锁。

### 2026-09-08 Bark HTTPS 协议验证

- 新增 `tests/bark_http.rs` 与测试专属 `fixtures/bark-https.cjs`。通过真实 TLS/HTTP 验证生产 `HttpBarkDelivery`，测试客户端只注入本地 DNS 解析与临时服务器证书，不关闭证书校验，不改变公网 HTTPS 地址约束，不使用用户设备密钥。
- 验证完整 POST /push 载荷，以及 200/code200 接收、400/code400 明确拒绝、错误码不匹配、502、坏 JSON、201/code200、307 重定向、断连和超时均保留未知。非法 HTTP、私网和嵌入凭据地址不发请求，重定向不跟随。
- 首次临时证书被 TLS 拒绝为 CaUsedAsEndEntity；明确设置服务器证书用途后通过，未降低验证规则。`/tmp/blackbox-bark-http-verified.log`：1 passed，0 ignored，覆盖上述分支，0.78s。测试服务及临时证书均已清理。
- 此项与既有通知数据库认领/重试测试共同验证发送协议与持久状态逻辑；不是外部 Bark/APNs 的设备送达证据。整体计划仍保留原生界面、生命周期与其他未完成项。
- 完整工作区 clippy、测试夹具 JavaScript 语法及 diff 检查通过；临时证书目录检查无残留。

### 2026-09-08 iPhone 横屏阅读

- Dev/Prod 两份 Info.plist 补齐 iPhone 左右横屏声明，保留 iPad 四方向声明。两份 plist 格式校验通过。
- 新增独立 `testDiaryRotationPreservesReadableContent`：真实登录/历史日记读取后旋转横屏，核对窗口方向、标题可达与宽度，再返回竖屏。iPhone 通过；iPad 仍没有在窗口等待阶段转为横屏，保留失败。
- 第一轮 App 局部截图出现黑区/错误裁剪，不能算视觉通过；改为模拟器整屏 `XCUIScreen.main.screenshot()` 后再跑 iPhone 独立测试，通过并人工核对完整横屏内容。证据 `/tmp/blackbox-diary-screen-orientation.xcresult` 及 native-updated/phone-light-diary-landscape.png、phone-light-diary-portrait-restored.png。iPad 仍需检查模拟器旋转/窗口设置及全 App 横屏布局，不以 iPhone 通过代替。

### 2026-09-09 原生设置保存与错误恢复

- 新增真实 API 原生配置验收。自动规则用例从关闭状态启用日记/动态、切换概率模式并保存，重启后重读开关，随后放弃未保存修改并再次核对服务端。iPhone 63.47s、iPad 66.75s 均通过；证据 `/tmp/blackbox-native-settings-controls.xcresult` 的该用例及归档 `native-updated/settings-automation-results.json`。同批次最初的模型测试失败，未将整个批次计为通过。
- 模型用例分别点选日记/动态模型、填写 1024 输出上限、保存并通过真实 GET 核对 `assignment_mode=custom`、对应 `effective_preset_id` 和参数，重启后核对页面的有效模型及个人配置来源。夹具使用独立名称的配置专用预设，没有可用模型凭据、不执行生成，不替代真实 Terra 链路验证。
- 初期测试定位/时序问题已按原生结构修正：开关行中实际 Switch 才响应点击；并行测试预设须唯一命名；数字需选中原值后替换；保存需等待编辑弹窗消失；系统 LabeledContent 将标题和值合并为可访问性标签。未为测试加入生产认证绕过或假成功路径。
- 无效数字用例同时发现真实交互缺陷：错误行位于键盘下方，原生断言 `error.isHittable` 失败（`/tmp/blackbox-native-model-validation-before.xcresult`）。TaskModelView 现在提交时移除参数焦点、失败时滚动到错误行，并保持输入；占位文字使用现有 bbSubtext。没有改变参数上限或服务端校验。
- 最终 `/tmp/blackbox-native-model-validation-fixed.xcresult`：两项用例在两台设备均通过，共 4 次运行、0 跳过。正常保存 iPhone 72.46s/iPad 75.27s；错误可见与输入保留 iPhone 36.14s/iPad 35.97s。截图确认键盘已收起，错误完整可读。结果归档 `native-updated/settings-model-results.json`，对应 `phone/ipad-light-model-saved` 与 `phone/ipad-light-model-error-after` 截图，修复前截图为 `phone-light-model-error-before`。
- 本轮配置验收为浅色竖屏；不覆盖全部三模式的原生逐字段编辑、深色大字体错误、VoiceOver/Reduce Motion、iPad 横屏、生成/回复生命周期及长列表性能。这些仍属于完整计划的未完成项。测试服务及其账号/预设已清理，未提交或推送。

### 2026-09-09 原生生成与回复生命周期

- 新增 `social-ui-provider.cjs`，仅供测试的可控 SSE 上游；真实 Rust API 创建任务，真实 worker 完成模型配置解析、HTTP/SSE 接收和事务提交。夹具不直接创建已完成任务或结果，先返回部分文本并暂停终止帧，等待 UI 执行离页、前后台和重启检查后再释放。
- `testMomentAndReplyRecoverAcrossNavigationAndRestart` 在 iPhone 96.08s、iPad 87.44s 通过（`/tmp/blackbox-native-lifecycle-all.xcresult` 中的该用例）。确认动态生成和评论回复在重启后沿用原任务；后台超过一个轮询间隔无新任务读取；最终每账号只有 2 次上游调用、2 条用量、1 条动态、1 条用户评论和 1 条回复，回复任务关联原评论，身份快照不变。归档 `native-updated/lifecycle-moment-reply-results.json` 与双设备 `*-light-lifecycle-server-evidence.json`。
- `testDiaryRecoversAndReopensSameResult` 在 iPhone 63.45s、iPad 61.09s 通过（`/tmp/blackbox-native-diary-foreground-settled.xcresult`）。当日有效分支有真实数据库互动记录；任务进行中前后台、离页和重启后继续观察同一 ID，完成后阅读结果，再次点击“写这一天”打开相同结果引用；最终仍是 1 次上游调用、1 条用量。归档 `native-updated/lifecycle-diary-results.json`。
- 测试修正保留根因证据：running 入库早于上游实际收到请求，因此等待同时核对两者；iPhone 前台缩放过渡期间返回点击落点为约 (146,178)，稳定后按钮中心为 (38,84)，原测试未返回伙伴列表。现在等待前台状态及导航栏恢复原几何位置再操作，双设备日记复测通过。失败测试提前清理账号使当时执行中的 worker 明确报 ownership changed；确认进程退出后才重启，不掩盖失败批次。
- 已人工核对动态/回复完成、日记再次阅读的整屏截图。双设备截图及可访问性树以 `*-light-moment-*`、`*-light-reply-*`、`*-light-diary-running-after-restart`、`*-light-diary-completed-result`、`*-light-diary-reopened-existing-result` 归档。
- 边界：本轮为浅色竖屏、记忆关闭、本地可控上游，证明原生任务恢复和真实 API/worker 一致性；不替代前述真实 Terra/Hindsight 验收，也未证明断网/响应丢失、退出换账号/服务器、失败重试的完整原生流程，或全 App 无障碍/横屏/长列表性能。完整目标仍进行中。
- JavaScript 语法、Swift 编译、diff 检查通过。所属 worker 和夹具服务均已停止，独立查询隔离库 users、social_generation_tasks、model_presets 均为 0；既有隔离 API/Web 预览未停止。未提交或推送。

### 2026-09-09 原生响应丢失与断网恢复

- 隔离代理增加显式 `drop-writes` / `offline` / `online` 控制。响应丢失在真实 API 完成响应后才断开应用连接；离线通过直接断开应用连接注入，不返回假成功、不修改生产客户端重试行为。
- `testLostResponsesAndOfflineRecoveryReuseOriginalWrites` 在 iPhone 78.43s、iPad 66.82s 通过，0 跳过，结果 `/tmp/blackbox-native-network-recovery.xcresult`。生成请求丢失响应后重启 App，点击“重试原请求”确认原任务；随后离线时错误保持可见，worker 完成后恢复连接并手动刷新，打开原结果。
- 同一用例再丢弃评论写入响应，重启后通过“重试发送原评论”确认原记录。两台设备均记录生成 202/评论 201 的成功响应被丢弃；对应重试沿用各自原幂等键。最终均为 2 个任务、2 次上游调用、2 条用量、1 条原评论及 1 条回复，草稿在确认后清除。离线各阻断 3 个应用请求，内容未被删除或伪装成已完成。
- 已核对恢复后双设备截图及 iPhone 离线错误截图。结果与实际服务器证据归档 `native-updated/network-recovery-results.json`、`*-light-network-recovery-server-evidence.json`，过程截图为 `*-light-moment-response-lost`、`*-light-moment-offline-with-task`、`*-light-comment-response-lost`、`*-light-lost-response-recovered-once`。
- 本轮验证应用到隔离 API 的传输故障和恢复，仍不等同于全部物理网络环境、日记专属断网流程、账号/服务器切换或可重试业务失败的原生验收。完整 UI/辅助技术/性能矩阵继续保留未完成项。

### 2026-09-09 原生账号与服务器切换隔离

- `testAccountSwitchIsolatesDraftsAndRunningTasks` 通过真实退出登录/重新登录，在 iPhone 136.15s、iPad 127.89s 运行通过。甲账号的动态任务保持执行时切换到乙账号；乙看不到甲的任务、结果或评论草稿，乙自己的草稿也不会回流。切回甲后原草稿和原任务恢复，甲最终只有 1 次调用/1 条用量，乙任务与用量均为 0。服务端证据归档 `native-updated/account-isolation-server-evidence.json`。
- `testServerSwitchKeepsSameAccountDraftsSeparate` 使用真实“自定义服务器地址”表单保存地址、重建 `AppState` 并再次登录；同一账号在两个独立转发地址下使用不同持久化缓存。iPhone 通过 `/tmp/blackbox-native-server-switch-fixed.xcresult`（144.83s），iPad 通过 `/tmp/blackbox-native-server-switch-ipad.xcresult`（134.61s）。两个地址均记录真实登录，服务器甲草稿切回后恢复，服务器乙草稿不串入；证据 `native-updated/server-switch-results.json`、`server-switch-ipad-results.json` 和 `server-isolation-routing-evidence.json`。
- 首次服务器测试因模拟器未暴露“全选”编辑菜单失败；改为输入字段实际删除序列后重跑通过。没有修改生产地址校验、没有通过启动参数冒充界面切换。测试明确区分同账号/不同服务器与不同账号/同服务器两种隔离关系。
- 本轮覆盖了账号退出、缓存归属、服务器表单切换和任务/草稿恢复；仍未完成账号切换时真实未完成回复、服务器不可达后的配置错误页面、三种自动规则逐字段编辑、完整 VoiceOver/Reduce Motion、iPad 横屏及全 App 性能矩阵。测试服务已停止，隔离库 users/tasks/presets 均为 0，未提交或推送。

### 2026-09-09 服务器错误页与失败任务恢复

- `testInvalidServerConfigurationIsVisibleWithoutFallback` 在 iPhone/iPad 通过，验证非法公网 HTTP 地址显示“服务器配置无效”和可执行的“恢复默认服务器”，不会进入登录页或回退到默认地址。首轮断言要求显示原始 URL，实际产品只展示稳定错误原因；已按当前界面修正断言，未修改配置校验。
- `testUnreachableServerAtColdStartRecoversAccountAndDraft` 在 iPhone 41.81s、iPad 46.85s 通过。已有登录会话在冷启动无法访问服务器时显示“暂时无法打开/重试”；连接恢复后重试，原账号和本地评论草稿恢复。截图归档 `native-updated/cold-start-unreachable-server`、`cold-start-account-and-draft-recovered`，结果 `/tmp/blackbox-native-startup-recovery-fixed.xcresult`。
- `testFailedPreparationRetriesSameTaskAndUncertainDoesNotRetry` 在 iPhone 66.04s、iPad 57.22s 通过：模型配置失败时无上游调用且任务可重试；修复配置后沿用原任务；SSE 错误后任务为“结果待核实”，无重试按钮，重启后也不增加调用。结果 `/tmp/blackbox-native-failure-recovery.xcresult`，截图与状态归档 `native-updated/failure-recovery-results.json`。
- 修复 `SocialGenerationView` 直接显示英文 provider 错误和内部 error code 的问题，按稳定错误码映射为中文说明，保留可选择文本和任务状态语义。修复后截图确认“模型请求结果暂未确认”可读；没有改变 Rust 错误码或重试策略。
- 夹具增加显式 model-key invalid/restore 和 SSE interrupt 控制，仅用于真实 API/worker 验收；不写任务完成结果、不伪造成功。相关 worker/夹具已停止，隔离库 users/tasks/presets 均为 0。当前完整计划仍保留断网日记专属流程、三种规则逐字段、账号切换中的回复、完整辅助技术/横屏/性能未完成项。

- 本地化修复后的失败/待核实用例已重新干净运行：`/tmp/blackbox-native-failure-localized-final.xcresult`，iPhone 64.71s、iPad 56.65s，均通过且 0 跳过。当前截图 `native-updated/phone/ipad-light-localized-generation-result-uncertain.png` 只显示中文“模型请求结果暂未确认，请稍后刷新任务状态”，不再显示 provider 英文错误或 `provider_result_unknown`；旧英文截图保留为修复前对照。

- AppState 冷启动失败文案已移除 `error.localizedDescription`，避免显示 `Networking.APIError error 1`；错误页只保留稳定中文“暂时无法恢复会话，请检查网络后重试。”。修改后 `testUnreachableServerAtColdStartRecoversAccountAndDraft` 在 iPhone 42.83s、iPad 48.83s 通过，结果 `/tmp/blackbox-native-coldstart-message.xcresult`，截图显示无英文内部错误。

- 日记专属 `testDiaryResponseLossReusesOriginalTask` 在 iPhone 48.48s、iPad 46.09s 通过：指定日期的 202 响应丢失后，重启和重试仍复用原任务，worker 只调用一次，完成后只生成一条日记和一条用量。结果 `/tmp/blackbox-native-diary-network.xcresult`，截图及可访问性树归档 `native-updated/phone/ipad-light-diary-response-lost`、`diary-response-recovered`，汇总 `diary-network-recovery-results.json`。

- `CharacterAutomationTests` 的 8 项规则/模板单测在 iPhone/iPad 共 16 次通过，0 跳过（`/tmp/blackbox-character-automation-tests-fixed.xcresult`，`native-updated/automation-rule-unit-results.json`）。覆盖定时、概率、随机时间段的字段编码与边界、非法持久化规则显式重置、随机期望条数不静默截断、模板/方案绑定保留与清除、保存失败保留输入。原生 UI 已验证开关和概率模式；完整三模式逐字段 UI 截图仍未补齐，不能用单测替代。

- 原生 `testAutomationSaveAndDiscardAcrossRestart` 已增加三模式逐字段检查：概率模式的判定间隔、定时模式的发布时间、随机时间段的开始/结束时间与期望条数均从实际系统表单出现并可切换。iPhone 96.68s 通过（`/tmp/blackbox-automation-all-modes-iphone.xcresult`）；此前同改动的 iPad 首轮通过，iPhone 首轮仅因结束时间未滚入视口失败，修正条件滚动后通过。原生 UI 仍在浅色竖屏，模板具体选择未在该用例逐项保存。

- 自动规则用例进一步加入真实日记/动态模板 Picker：每次夹具创建专属模板，页面实际进入两个“表达模板”导航选择器、选择并返回，保存后按 CharacterResponse 的模板 ID 核对绑定。最终 `/tmp/blackbox-template-navigation.xcresult` 在 iPhone 88.75s、iPad 87.06s 通过，0 跳过；结果归档 `native-updated/automation-template-ui-results.json`。首次失败由 Picker 选择后仍停留在导航页造成，补上真实返回操作后通过。模板绑定测试夹具已清理，prompt_templates 原生测试行数为 0。

- 当前源码完整原生审计 `/tmp/blackbox-native-current-audit.xcresult` 仍未通过：iPhone 浅色/深色均报告动态短文 `textClipped`，但截图中正文三行完整可见；深色还报告日记正文重复审计提示和“记忆已关闭”对比度；任务模型无可用模型提示在大字体下被标记裁切。iPad 两种外观均在横屏窗口等待处失败，未到任务模型页。没有添加忽略规则；这些项目仍需真实辅助技术复核或布局修复。

- 针对上述审计，本轮将 MomentCard 的“记忆已关闭”状态改用正文色，并为任务模型无可用提示增加最小可换行高度；`MomentLogicTests` 与 `DesignAccessibilityTests` 均通过。完整深色审计尚未重新通过，动态正文的 `textClipped` 和 iPad 横屏问题仍保留，不把局部修复包装成全量通过。

- 最新深色审计确认日记详情页的“记忆已关闭”仍使用旧的 `DiaryDetailView.memorySyncRow` 辅助色；已改为关闭状态使用正文色，保留其他同步状态的辅助色。该改动尚待下一轮完整深色审计验证。
- 为验证浮点尺寸和文本布局，MomentCardView 调整了折叠文本的 `lineLimit`/`fixedSize` 顺序，MomentLogicTests 通过；调整后审计仍保留上述原始报告，因此不能声称 textClipped 已解决。发送按钮尺寸断言改为对模拟器浮点值取整，避免 43.999999pt 数值误差。

- 再次移除动态正文的 `fixedSize` 并运行当前深色大字体审计，`textClipped` 仍报告同一可见且完整的三行正文（高度 101.7pt），说明该项更可能是 XCTest AccessibilityAudit 对 SwiftUI 行数节点的误报，但尚未有 VoiceOver 实机/辅助技术证据可以关闭它。当前不添加忽略规则，保留 `/tmp/blackbox-dark-audit-nofixedsize.xcresult` 作为对照。

- 针对审计中的状态可读性，本轮将 `DiaryDetailView` 的关闭记忆 Label 显式设为正文色，并给任务模型无可用状态行增加最小高度；`DesignAccessibilityTests` 与 MomentLogicTests 通过。最新深色审计仍报告动态正文 `textClipped`、任务模型状态 `textClipped` 和 iPad 横屏未旋转，保留为待真实辅助技术/设备设置复核项。
- JavaScript 语法、Swift 编译与 diff 检查通过；所属 worker/夹具进程已停止，隔离库 users、tasks、presets 独立查询均为 0。未提交或推送。

- 最新一次深色审计仍报告动态正文和模型空状态裁切；日记记忆行已进一步固定为正文色，等待下一轮完整审计确认。iPad 横屏未旋转仍是独立设备问题，未添加忽略规则。

- DiaryMemorySyncTests 与 DesignAccessibilityTests 在 iPhone/iPad 双设备通过，BlackBox-UIAcceptance 当前源码构建成功（/tmp/blackbox-diary-memory-final-tests.log、/tmp/blackbox-uiacceptance-final-build.log）。这些检查确认状态层和颜色 token 未回归，但不替代仍失败的完整深色审计。

- 当前源码 `BlackBox-Dev` 原生单元回归已完成：`/tmp/blackbox-native-unit-regression-20260909.xcresult` 在 iPhone/iPad 各 183 项通过，共 366 次、0 跳过；涵盖日记/动态状态、任务与回复并发、缓存隔离、服务器配置、时区及设计颜色。结果归档 `native-unit-regression-20260909.json`。这不替代仍失败的完整 UI 无障碍/横屏审计。

- 全 App 动效复查发现聊天页贴纸建议条和最新消息原先无条件使用缩放/位移转场；已按 `accessibilityReduceMotion` 改为仅淡入。`BlackBox-Dev` 当前源码构建成功（`/tmp/blackbox-chat-reduce-motion-build.log`），但尚未完成系统 Reduce Motion 开关下的完整页面实机审计。

- 2026-09-09 Reduce Motion 尝试：启动指定模拟器并运行长文/月选择流程时，iPad 在长文内容已显示的情况下未出现“展开全文”，测试在该断言失败（/tmp/blackbox-reduce-motion-flow.xcresult）。这不是忽略审计；说明减少动效环境下动态正文几何测量/展开条件可能未稳定更新，需要修复后重跑。模拟器一次 `simctl spawn` 报告 phone session 不可用，未将该环境错误算作应用通过或失败。

- 修复动态全文测量根因：隐藏全文 Text 之前继承外层 `lineLimit(6)`，导致长文全文高度被截断，Reduce Motion 下“展开全文”不出现。现改为独立无行数限制的测量 Text；`testMonthSelectionAndReversibleLongMoment` 在 iPhone/iPad 均通过（/tmp/blackbox-long-moment-measurement-fix.xcresult），结果归档 native-updated/long-moment-measurement-fix-results.json。服务与测试数据已清理。

- 重启专用 iPad 模拟器后，testDiaryRotationPreservesReadableContent 横屏/竖屏回归通过（38.71s，/tmp/blackbox-ipad-rotation-reboot.xcresult）。此前横屏等待失败来自模拟器窗口状态，应用方向声明和正文宽度检查在重启后正常；仍需全 App 横屏页面矩阵。

- 重启后的完整登录入口横屏验收已通过：`StreamingAcceptanceTests/testLoginAccessibilityAndLandscapeLayout` 在专用 iPad 16.27s、iPhone 16.64s 通过（`/tmp/blackbox-login-landscape-audit.xcresult`，`native-updated/login-landscape-results.json`）。iPad 横屏检查登录字段可达并恢复竖屏，两个设备均完成登录页无障碍审计；结合日记横屏通过，主要入口方向声明可用。仍未覆盖聊天/发现/设置等全部页面横屏矩阵。

- Reduce Motion 代码复查又发现聊天空态区块在关闭动画后仍保留初始 12pt offset；现改为 Reduce Motion 时零偏移，普通模式保留入场动画。BlackBox-Dev 构建成功（/tmp/blackbox-reduce-motion-final-build.log），但系统 Reduce Motion 实测仍待模拟器状态稳定后完成。

- 伙伴主页记忆预览原先用普通 VStack 遍历全部记忆，长列表会一次性创建所有行；已改为 LazyVStack。BlackBox-Dev 构建成功（/tmp/blackbox-lazy-memory-build.log），内容和预览上限未改变。当前尚未做 1000 条记忆的滚动性能基准，因此不宣称长列表验收完成。

- 最近布局、颜色、动效与惰性列表改动后的完整 `BlackBox-Dev` 原生单元回归已通过：iPhone/iPad 各 183 项，共 366 次、0 跳过（`/tmp/blackbox-native-full-regression-20260909.xcresult`，汇总 `native-full-regression-20260909.json`）。

- 最近 UI 修复后的完整 BlackBox-Dev 原生单元回归再次通过：iPhone/iPad 各 183 项，共 366 次、0 跳过（/tmp/blackbox-native-full-regression-20260909.xcresult；native-updated/native-full-regression-20260909.json）。

- 后端最终质量门禁重新通过：cargo clippy --manifest-path rust/Cargo.toml --workspace --all-targets --all-features -- -D warnings 成功（/tmp/blackbox-final-clippy-20260909.log）；隔离 social_worker_faults 5 项和 social_worker_queue 1 项真实 worker/Redis/PostgreSQL 测试全部通过（/tmp/blackbox-final-worker-faults-20260909.log、/tmp/blackbox-final-worker-queue-20260909.log）。测试库 users/tasks/presets 均为 0。

- 仓库级 `make test` 在当前工作树通过：Rust 测试 503 passed、0 failed、49 explicit ignored；前端 Vitest 128 test files / 911 tests 全部通过（/tmp/blackbox-make-test-20260909.log）。显式忽略项是需要隔离基础设施的集成测试，已在此前单独运行故障矩阵；本结果不替代未完成的原生 UI 审计。

- 交付层复核：`make check-ios-contract` 通过，Rust `cargo fmt --all -- --check` 通过，`BlackBox-Dev` 全量单元与 `make test` 均为绿。尝试直接运行 Networking scheme 时，Xcode 明确提示该 scheme 未配置 Test action；改用 BlackBox-Dev 也提示 NetworkingTests 不在 test plan。未将这两个命令配置错误算作代码失败，Networking 既有 28 项通过结果仍以 make test-ios 的已归档证据为准。

- 针对上轮 `make test-ios` 在 StickerSearchTests 尾部挂起，单独运行 `BlackBox-Dev -only-testing:BlackBoxTests/StickerSearchTests` 已通过：6 项、0 失败、0.08s（/tmp/blackbox-sticker-search-isolated.log）。因此贴纸搜索逻辑无回归；`make test-ios` 的尾部挂起归为测试计划/收尾环境问题，未将其包装成全量通过。

- 最终静态门禁复核通过：Rust fmt、workspace clippy（`-D warnings`）、`make check-ios-contract`、前端 ESLint、两个测试夹具 `node --check` 与 `git diff --check` 均成功。该门禁覆盖当前源码一致性，不替代未完成的原生辅助技术和性能实测。

- 重启专用 iPad 后重新执行 `testSocialLight`，已成功进入日记横屏审计阶段，排除了此前窗口未旋转导致的早期失败。当前审计仍因动态正文/任务模型状态的 `textClipped` 及日记状态对比度报告失败；横屏本身不再是该批次的失败原因。证据 `/tmp/blackbox-ipad-full-audit-reboot.xcresult`。

- 任务模型无可用状态从单一 Label 改为图标+可换行文本容器，保留合并无障碍语义与 64pt 最小高度；TaskModelTests/DesignAccessibilityTests 通过。随后深色审计运行器无详细诊断即失败，未将该项标为通过，需下一轮从明确 AX 证据复核。

- 当前 `make test` 复跑发现前端卸载竞态：use-admin-model-catalog 在卸载后执行 setLoading(false)，导致 Vitest 环境关闭后的 window is not defined 未处理错误。已用 mounted ref 阻止卸载后状态更新；相关页面5项测试、前端全量128文件/911项以及 ESLint 均通过，未处理错误消失。该修复不改变目录加载/同步语义。

- use-admin-model-catalog 卸载竞态修复后的 `make test` 复跑通过：Rust 503 passed、0 failed、49 explicit ignored；前端 128 files / 911 tests passed，未再出现 `window is not defined` 未处理错误（/tmp/blackbox-make-test-after-unmount-fix.log）。

- 任务模型空状态改为独立图标+文本后，TaskModelTests/DesignAccessibilityTests 通过；最新深色审计仍报告动态正文与模型状态 textClipped、日记记忆 contrast，说明 XCTest 审计仍需真实 VoiceOver/辅助技术复核，未添加忽略规则。测试服务和数据库已清理。

- 日记详情记忆状态从系统 Label 改为显式图标+文本容器，避免辅助色被 Label 内部样式覆盖；DiaryMemorySyncTests 与 DesignAccessibilityTests 通过（/tmp/blackbox-diary-label-container-tests.log）。完整深色审计仍待重跑。

### 2026-09-09 中断后续验收

- 已取回中断前的 `/tmp/blackbox-final-diary-label-tests2.xcresult`：DiaryMemorySyncTests、DesignAccessibilityTests、MomentLogicTests 共 30 项在 iPhone/iPad 各运行一次，60 次运行全部通过、0 跳过。
- 新增 `testAccountSwitchDuringReplyKeepsOriginalAttribution`：甲账号发送评论并等待真实 worker 开始回复，退出登录乙账号，在乙账号使用期间完成回复，再登录甲。iPhone 114.15s、iPad 118.03s 通过，0 跳过（`/tmp/blackbox-reply-account-switch-fixed-20260909.xcresult`）。甲保留原评论、身份快照、任务 ID 和结果引用，只有一条回复、一次上游调用及一条用量；乙任务/评论/用量均为空或 0，UI 无甲的内容。
- 首轮失败来自夹具的生命周期查询仅解析生成任务结果，没有读取预置动态，导致 `Interaction` 解包失败；清理仍运行的任务后 worker 显式报 ownership changed。现由夹具保留预置动态 ID，使用真实 GET 查询其评论；干净重跑成功，没有修改生产回复或账号隔离逻辑。
- 该用例的双设备截图、AX 树和服务端结果共 14 个附件已核对并归档至 `native-updated/*-light-account-*-reply-*`、`*-light-reply-account-isolation-server-evidence.json`，汇总为 `reply-account-switch-results.json`。
- 按 Makefile 指定入口运行 `swift test --package-path ios/Packages/Networking --skip IntegrationTests`，28 项确定性测试通过（`/tmp/blackbox-networking-resume-20260909.log`）。这补齐当前 Networking 包回归，不代表外部链路集成或整个 `make test-ios` 已重新通过。
- `testMainPagesRemainReachableAcrossRotation` 覆盖发现、日历、会话列表、聊天、伙伴主页、自动规则、动态评论、我的、设置和任务模型，逐页横屏后恢复竖屏，核对关键控件可操作及水平边界。iPad 在 `/tmp/blackbox-rotation-dark-resume-20260909.xcresult` 的该用例通过（116.33s）；iPhone 在 `/tmp/blackbox-rotation-performance-fixed-20260909.xcresult` 的该用例通过。后者性能用例因夹具观测路径错误失败，后续批次被主动中断，因此只认领明确通过的 iPhone 方向用例，不将整个结果包计为通过。80 个截图/AX 附件归档为 `native-updated/{phone,ipad}-light-rotation-*`。
- iPhone 首轮设置页滚动失败的原始事件记录显示“Swipe up Application”被合成为横向 (337,201)→(537,201)，目标没有窗口尺寸信息。改为对实际 CollectionView/ScrollView 发出滑动后方向用例通过；未修改生产设置页布局。截图确认滚动后任务模型入口可操作，但此用例不等同于深色大字体、完整键盘或所有文本的无障碍审计。
- 当前深色大字体审计仍失败：动态正文 textClipped，自动规则部分标题及日记正文/记忆状态 contrast 报告保留（`rotation-dark-resume-results.json`）。截图可见完整文字；CVS Health 的公开 SwiftUI 无障碍测试项目也记录了同类审计误报，但这不能直接证明本项目所有报告均为误报，因此不添加忽略规则。参考：https://github.com/cvs-health/ios-swiftui-accessibility-techniques/blob/main/iOSswiftUIa11yTechniques/Documentation/XCTestAccessibility.md 。
- 核对 Apple 官方说明后，VoiceOver 的真实朗读/手势验收明确列为物理设备前置条件；模拟器 AX 树不能替代。计划未授权真机安装或签名，当前保持未完成，不再把重复模拟器审计当作 VoiceOver 验证路径。
- 千条动态 `testThousandMomentScrollPerformanceAndInteraction` 在 iPhone 115.01s / iPad 117.53s 通过、0 跳过（`/tmp/blackbox-thousand-feed-final-20260909.xcresult`）。夹具实际各有 1000 条动态；测试发出 4 / 5 次带游标分页请求，三轮各八次上滑后仍能输入草稿并看见发送按钮。归档 `thousand-feed-performance-results.json`、`thousand-feed-performance-metrics.json` 和双设备十个截图/AX/分页证据附件。
- 三轮八次滑动的时钟耗时分别约 20.54–22.28s / 20.99–21.57s（包含 UI 自动化手势与等待，不是帧时间）；App CPU 每轮 3.67–3.81s / 3.86–4.09s，峰值物理内存最高 86.97 MB / 91.92 MB。只建立模拟器基线，不承诺真机帧率、不新增产品数据上限，也没有把未全量加载的 1000 条数据说成同时驻留内存。
- 性能首轮分页观测错误地匹配 `/api/v1/moments`，实际契约为 `/api/v1/moments/feed`。修正测试代理后重新启动夹具并独立运行双设备性能用例通过；不使用被中断批次的性能结果作结论。
- 本轮所属夹具/worker 已停止，18082 无监听；隔离库 users、social_generation_tasks、model_presets、ai_moments 均为 0。JavaScript 语法与 `git diff --check` 通过，全部 310 个证据文件的凭据模式检查无命中。未提交、推送或部署。
