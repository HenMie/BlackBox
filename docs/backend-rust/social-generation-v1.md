# 日记与动态持久任务契约 v1

日期：2026-09-07，更新于 2026-09-08。实施目标：[日记、动态与 iOS 完善计划](../plans/diary-moments-ios-completion-2026-09-07.md)。本文件固定实施契约；端点与迁移已在本地实装，验收仍在进行，不代表已经部署上线。

## 数据归属与配置

内容属于 user + character；日记额外属于当地日历日期，动态评论归因到发送时的 profile。客户端切换身份不改变已有内容或请求的归属。任务模型为 `diary` / `moment`，回复评论使用 `moment`；有效配置由服务端现有 settings/model resolver 决定。

`diary_enabled` / `moment_enabled` 表示自动任务开关。手动生成不依赖自动开关，阅读历史也不依赖开关。停用账号、删除伙伴仍必须在执行前复查。

规则写入使用 `social_auto_rules` 的严格解析：字段错误返回 HTTP 422 / `invalid_auto_rule`，message 指明字段，不修剪、不 clamp。创建省略配置、PATCH 显式 null 按既有契约采用可见的默认规则；提交具体对象则必须有效。读取存量非法对象仍返回原数据供修正，不伪造有效规则。

- 日记：`{"time":"23:00"}`，以用户本地时间决定目标日；首次到期记录输入截止时间，后续恢复保持相同快照。
- 动态：`mode` 为 `fixed_time` / `probability` / `random_window`；要求正的 `daily_max_posts` 和当前模式参数。其他模式参数允许省略，若提供则同样校验。
- 定时：`fixed_time.time`；概率：`probability.interval_minutes` 为日内周期 1–1440，`probability.probability` 为 0–1。
- 随机窗口：同一当地日内 `start_time < end_time`，`posts_per_day` 为正的期望值且不大于日额度。保留现有期望分布，不宣称每天固定条数。
- 手动动态会计入当日已经发布的数量，因而减少后续自动额度；用户显式手动生成本身不受自动额度阻止。认领自动任务时还计入在途任务和结果待核实任务。

## API

沿用现有生成路径，升级响应为持久任务；不另保留同步生成的生产分支。

| 操作 | 路径 | 结果 |
| --- | --- | --- |
| 主页日记预览 | `GET /api/v1/diary/recent?character_id=` | 最新三篇的 `id, entry_date, excerpt`；excerpt 最多 240 个字符，仅用于展示，正文仍从按日期读取端点获取；不受自动开关影响 |
| 按日期写日记 | `POST /api/v1/diary/generate` | 请求仍为 character_id + target_date；必须有 Idempotency-Key；202 返回 SocialGenerationTask |
| 手动催更 | `POST /api/v1/moments/generate` | character_id；手动调用只接受 manual；必须有 Idempotency-Key；202 返回任务 |
| 任务历史/恢复 | `GET /api/v1/social/tasks?character_id=&kind=&cursor=&limit=` | 账号授权、稳定 created_at/id 游标；kind 为 diary / moment / moment_reply |
| 自动调度状态 | `GET /api/v1/social/schedules?character_id=` | 日记/动态最近一次判定、关联 task_id、配置错误码及检查时间；账号授权，供规则设置页恢复 |
| 查看任务 | `GET /api/v1/social/tasks/{task_id}` | 200 当前状态及结果引用；他人资源 404 |
| 通知状态 | `GET /api/v1/social/tasks/{task_id}/notification` | 账号授权；无对应事件时 404；sent 只表示 Bark 确认接收，不表示设备已读 |
| 通知重试 | `POST /api/v1/social/tasks/{task_id}/notification/retry` | 仅明确拒绝的 failed 可重新 pending；uncertain 不自动或隐式重放 |
| 重试已确认失败 | `POST /api/v1/social/tasks/{task_id}/retry` | 原任务递增 attempt；并发重试只一次 queued；不可重试状态 409 |
| 评论 | `POST /api/v1/moments/{moment_id}/comment` | Idempotency-Key + 原 content/profile；201 返回评论和 reply_task_id；评论与派发记录原子提交 |
| 设置点赞 | `PUT /api/v1/moments/{moment_id}/like` | `{ "liked": true/false }`；200 返回确认状态；同目标重复提交无反转 |
| 动态记忆重试 | `POST /api/v1/moments/{moment_id}/memory-sync` | 与日记同义；仅重试同步，无生成调用 |

任务 DTO：`id, kind, character_id, status, target_date?, source_interaction_id?, result_id?, attempt, error_code?, error_message?, retryable, created_at, updated_at`。内容读取仍使用所属域端点；任务不把内部模型凭据、完整 prompt 或存储路径暴露给用户。

日记已存在时创建/复用 completed 任务并指向现有 entry，不调用模型。无互动为 skipped / `no_interactions`。相同幂等键不同参数为 409 / `idempotency_conflict`。响应遗失后重用同键查询原结果，不能另起生成。

## 状态机

```mermaid
stateDiagram-v2
    [*] --> queued: 接收且持久化
    queued --> running: 原子认领
    running --> completed: 正文与usage原子提交
    running --> skipped: 无互动或明确不需生成
    running --> failed: 明确失败且不存在未确认输出
    running --> uncertain: 请求已发出且执行结果不明
    failed --> queued: 显式重试且允许
    running --> queued: 请求未发出前租约失效
    uncertain --> completed: 找到已持久化结果并对账
```

`running` 内部阶段为 preparing / provider_started / result_saved；在发送上游请求前持久化 provider_started。应用或 worker 不能将 EOF、超时或数据库故障包装成 completed。

对于 uncertain，不自动重新生成；展示“结果待核实”，保留原 task ID 和可查错误。没有上游幂等/查询证据时不能声称旧请求从未执行。用户再次发起新任务是另一笔明确请求，不能伪装为旧任务的无成本重放。

## 持久化与派发

复用 `async_jobs` 作为任务主记录，使用社会功能专属关联表承载 character、业务键、输入快照、来源评论、认领租约和错误码，避免改变备份任务的含义。字段实现时和现有备份清理查询逐一核对。

同一事务完成任务和待派发记录写入；评论事务同时完成评论、回复任务及待派发记录。Redis 只是工作通知通道，PostgreSQL 的待派发记录为提交事实。dispatcher 发送失败记录错误并重试，不能删除唯一的待派发事实。

worker 接收 task ID 后必须通过数据库原子认领；重复 Redis 消息只查询现状或确认已完成。模型调用期间不持有 SQL 事务。正文、来源关联、成功结果和 usage 用同一短事务保存。

每次上游尝试都有独立记录；成功/失败/不确定尝试分别记录，不能把重复模型调用隐藏为一条“成功记账”。上游未知 usage 不捏造为实际零值。

调度 occurrence 独立持久化：固定时间按当地日期唯一；概率/窗口按规则修订和当地日期/分钟保存决策与随机值；相同 occurrence 重放不重新掷骰。到期任务的补派发不等于补写任意历史日期。DST 重复分钟复用同一日内 occurrence；不存在的固定时间使用该日时钟跃迁后的第一个可执行 tick，且仍受日期唯一约束。

实际调度入口为 `social_scheduler::run`，scheduler 的 `social`/`all` 模式调用它。沿用既有 tick 间隔与单轮验收次数配置。概率模式按本地 interval 桶记录决定，漏过桶起点时在同一桶的首个实际 tick 判定，不补掷此前全部桶；随机窗口按实际到达的本地分钟判定。固定时刻在当天到期后的首个实际 tick 提交一次。旧预览工具及 target_minute/target_date 环境覆盖已删除；生产调度时钟来自 UTC now，日期来自用户时区。运行循环只读取间隔和可选单轮验收次数，不再读取旧队列过期重投参数。

动态额度占用为当前当地日已发布数量，加全部 queued/running/uncertain 动态任务，包含跨日积压；确认失败或跳过不继续占用。与手动提交使用相同账号/任务种类事务锁；人工显式提交本身不受自动额度限制。调度记录、任务和 outbox 原子提交，Redis 暂不可用不会丢掉已确认接收的自动任务。非法规则或时区写入伙伴调度状态并继续其他伙伴；数据库故障原样中止当前轮。

## 记忆、通知与恢复

内容生成、Hindsight 同步、Bark 通知分别持久化状态。记忆关闭为 disabled；启用后的新任务为 pending → processing → completed/failed，历史未知为 unconfirmed，不能将其冒充处理中。同步失败保留内容，重试使用原 document/operation 归属。

Hindsight recall 失败是生成前的明确任务错误；空 results 是合法无记忆。默认模板和真实当天消息仍是生成输入，不能将 malformed 响应或查询错误视为正常空上下文。

Bark 失败持久记录，与生成结果独立；遵守现有主开关、事件和聊天子开关。上游已接受但响应丢失的通知同样存在送达不确定性，不能无条件反复发送。

新社会任务在正文事务内写入 `bark_notification_deliveries`，以原 task_id 唯一归属；只覆盖日记、自动动态及评论回复，手动动态不通知。标题使用伙伴名，日记使用目标日期，正文沿用前 60 字摘录；不保存设备密钥或完整 Bark 地址。写入时关闭通知为 disabled，worker 投递前再次检查账号与开关，重新启用不补发 disabled 历史。

投递短事务使用行锁认领，租约与 token 隔离并发 worker。发送前持久标记 sending；过期 sending 变为 uncertain，绝不自动重发。HTTP 200 且响应 JSON code=200 才标为 sent；明确连接失败或匹配的 4xx 拒绝为 failed，超时、坏响应、网关异常为 uncertain。failed 通过上述端点显式重试，重试不执行生成或记忆操作。30 秒 HTTP 超时负责让无响应请求进入可查终态；worker 20 秒续约、60 秒租约均为内部恢复参数，不限制用户生成次数。判定依据为 [Bark 官方发送实现](https://github.com/Finb/bark-server/blob/master/route_push.go)。聊天通知仍沿用独立的旧发送函数，未纳入此次社会任务持久投递；旧社会 closeout 通知入口已删除。

备份保存内容与同步元数据，恢复后历史 running/queued 任务不得自动付费重跑，通知不得自动重新发送；标记待核对并保留结果引用。升级前停止旧 worker，确认在途任务结束或记录未确认状态，再部署迁移、新 worker/API 和同步更新的客户端。旧 Redis 消息不直接套用新任务状态，需显式迁移/清理方案和归属核对。

### 旧队列切换

生产 `blackbox-worker` 的 moments/diary/all 模式只执行持久社会任务。新通知队列分别为 `${RUST_MOMENTS_QUEUE_NAME}:tasks-v1` 和 `${RUST_DIARY_QUEUE_NAME}:tasks-v1`，不再附带消费旧 envelope 队列。默认旧 ready 名称为 `rust-moments-worker`、`rust-diary-worker`，配套 processing 和 deadline 名称分别追加 `-processing`、`-processing-deadline`；dead-letter 使用各自 `RUST_*_DEAD_LETTER_QUEUE_NAME` 配置。

1. 停止旧 scheduler，停止接收旧客户端生成/评论请求。让旧 worker 已认领的请求完成；无法确认上游结果的在途请求记录为待核实，不以停机推断未生成。
2. 停止全部旧 worker，备份 PostgreSQL 与 Redis。记录上述四类 key 的名称、类型和元素数量；通过 Redis DUMP 或 RDB 保存原始 envelope，保留账号/伙伴/日期/来源评论及执行尝试证据。不要将内容或凭据输出到公开日志。
3. 将存在的旧 key 用 RENAMENX 移至带升级批次的封存名称，确认目标不存在并逐项核对数量。封存后保留原始数据供核对，暂不删除；此步骤只在实际升级时执行，本次本地验证不修改业务队列。
4. 应用迁移 0007 至 0011，部署同步更新的 API、worker、scheduler 和客户端。先验证新 `:tasks-v1` 派发与数据库认领，再开放生成请求。
5. 按旧 envelope 的业务归属核对已保存日记、动态及评论回复。已有结果只记录引用；无供应商幂等或执行证据的消息保留待核实。只有用户明确要求补生成时，才由新接口创建新请求，不批量自动重放旧消息。

旧预览、入队 scheduler、envelope worker、三个同步生成 closeout 及专用队列契约模块已从源码删除；重复计费实现和旧社会事件即时 Bark 派发也已删除。历史日记的既有 Hindsight operation 读取/重试仍保留，供未迁入持久同步任务的存量条目恢复。进程级回归 `production_workers_leave_legacy_envelopes_untouched` 使用独立旧队列标记，分别启动 moments 与 diary 单轮 worker，验证正常退出且旧消息未被取走；删除后的新持久任务数据库集成测试也须实际运行。

## 进程与网络故障验收

`rust/crates/api-shell/tests/social_worker_faults.rs` 使用隔离 PostgreSQL/Redis、真实 `blackbox-worker` 子进程和本地 OpenAI SSE 测试服务。运行前必须应用当前迁移并指定专用数据库；禁止指向业务库。测试服务只属于测试夹具，不进入生产代码。

```sh
BLACKBOX_SOCIAL_TEST_DATABASE_URL='<isolated PostgreSQL URL>' \
BLACKBOX_SOCIAL_TEST_REDIS_URL='<isolated Redis URL>' \
cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell \
  --test social_worker_faults -- --ignored --test-threads=1
```

- HTTP 502、缺失结束帧、流内错误：保留 uncertain 状态，部分内容不入正文表，不伪造用量；再次启动 worker 不调用上游。
- 数据库提交失败：针对测试用户安装延迟约束触发器，在 COMMIT 时拒绝用量插入，验证正文、用量、同步及通知事务回滚；租约过期恢复为 uncertain。
- 收到部分响应后终止进程、重复队列通知：第二 worker 无法抢占有效认领；终止后的恢复不会重复调用上游。
- Redis 真实连接失败：任务仍 queued，outbox 明确记录 queue_unavailable；恢复后只保存一个结果及一条用量。
- HTTP 超时：通过注入 250ms 客户端超时验证真实 Gateway 适配器，不改变生产期限。生产社会模型客户端当前未配置总时限，因此该用例不证明无限无响应会自行终止。

测试主动推进数据库租约/outbox 到期时间以避免等待恢复间隔；这验证恢复分支，不等同于实测完整超时墙钟时间。测试完成或断言失败会清理自己创建的账号、预设、队列与触发器；夹具初始化使用单一事务。单次 worker 等待最多 60 秒。外部供应商正常生成的证据另外保存在执行记录中。

`tests/bark_http.rs` 另用 Node.js/OpenSSL 生成临时服务器证书，验证生产 `HttpBarkDelivery` 的真实 TLS/HTTP 请求。仅测试客户端注入域名解析和证书信任，不关闭证书校验或修改生产地址校验，也不发送到真实设备。

```sh
cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell \
  --test bark_http -- --ignored
```

该用例核对 JSON 载荷、200 接收、400 拒绝、状态码与 JSON 不匹配、502、坏 JSON、非 200 成功码、重定向不跟随、断连和超时；公网 HTTPS/凭据规则不符合时确认无网络请求。测试结束清理本地服务与临时证书。此证据覆盖 Bark HTTP 协议边界，不证明 APNs/设备最终送达。

## 原生页面结构

```text
伙伴主页
  日记预览 → 月份列表 → 日期详情（正文 + 独立记忆状态）
                    → 选择日期写日记 → 任务状态 → 原日期详情
  动态预览 → 单伙伴动态流（复用动态 Tab）
  自动规则 → 日记时间 / 动态模式 / 模板绑定 / 最近任务

动态 Tab
  混合流 → 展开评论 → 查看原评论及其 TA 回复状态
                    → 发送评论（当前身份）

我的 → 设置 → 任务模型 → 日记 / 动态的模型与允许参数
发现 → 日历 → 日期日记（复用同一详情与同步状态）
```

界面不增加独立“任务仪表盘”：状态放在对应日期、动态和评论下方。全 App UI 整改、截图、无障碍与真实链路证据记入本轮验收记录。
