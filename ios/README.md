# BlackBox iOS

iOS 客户端。第一波(设计系统 + App 骨架 + 登录/注册)、第二波
(会话列表 P3 + 伙伴列表 + 创建/编辑伙伴 P5)、第三波(聊天页 P4)与
二期第一波(A5 聊天页模型选择器 + A2 用量统计 + B1/B2/B4 backlog)、
二期第二波(A1 日记只读 + A3 数据备份/导出闭环 + B5 消息真·倒序分页)、
二期第三波(A4 prompt 模板:查看 + 切换 + 块编辑器)、
身份体系波 A(IdentityStore 全局身份状态 + 会话列表按身份过滤聚合 +
建会话绑当前身份 + 我的页身份卡切换 + 伙伴主页「换个身份聊」)、三期动态
(动态 Tab 后改为「发现」页聚合:动态混合流 + 点赞评论 + TA 回复 + 伙伴主页
催更 + Tab 红点;diary/moment 生成路径消费 prompt 模板)已落地;
`Debug/DebugView.swift` 为临时调试界面,已从主流程摘掉,保留文件待后续从设置页进入。

## 环境要求

- Xcode 26.6+(首次使用需 `sudo xcodebuild -license accept`)
- XcodeGen(`brew install xcodegen`),工程文件不入库,由 `project.yml` 生成
- Swift 6.x(Xcode 26.6 自带 6.3.x)
- 本地后端:Rust 后端跑在 `http://127.0.0.1:8080`(Dev configuration)

## 目录结构

```
ios/
  project.yml            # XcodeGen 规格(唯一工程事实来源)
  Contracts/openapi.json # vendored OpenAPI 快照(契约唯一事实来源在仓库)
  Configs/Dev.xcconfig   # API_BASE_URL = http://127.0.0.1:8080
  Configs/Prod.xcconfig  # 占位 https://api.example.com
  BlackBox/              # app target(SwiftUI,@main,iOS 26 only)
    BlackBoxApp.swift
    App/                 # RootView 启动分流(F0)、SplashView(P0)、AppState(登录态/F8/ModelContainer/头像缓存)
                         #   + IdentityStore(全局身份:当前身份按 user id 隔离持久化,冷启动恢复/回落默认)
    Auth/                # 登录页(P1)、注册页(P2)、表单样式与错误文案映射
    Main/                # MainTabView 4 Tab 骨架(对话/伙伴/发现/我的,selection 绑 AppState.selectedTab)
    Discover/            # 发现页(功能聚合入口:动态 / 日记 / 后续新功能;多伙伴入口弹 CharacterPickerSheet)
    Conversations/       # 会话列表页(P3):网络为先 + SwiftData 缓存、本地置顶/已读、行/骨架/时间格式化
                         #   + 按当前身份过滤、同伙伴防御性聚合、新身份空态(身份体系波 A)
    Characters/          # 伙伴 Tab 列表、创建/编辑伙伴(P5)、伙伴主页占位(波 4 替换)
    Chat/                # 聊天页(P4):ChatStore(B5 desc 倒序分页历史/流式/排队/分支状态机)+ ChatTree(分支装配)
                         #   + ChatView/MessageRowView/ChatInputBar/ChatSheets
                         #   + ModelSelector(A5 按会话模型选择,药丸+弹层)+ ChatImageCompressor(B2 上传前压缩)
                         #   + ConversationPromptStore(A4 查看层:"设定与消耗"弹层的 prompt 区)
    Diary/               # 日记(A1 只读):伙伴主页预览 → 列表(倒序卡片流)→ 详情(MarkdownUI 渲染)
    Prompts/             # 人格模板(A4):列表(按 scope)+ 详情(块编辑器:增删改/开关/拖拽排序)
                         #   + 块编辑 sheet(变量插入)+ render-preview 预览 + 伙伴模板切换器
    Profile/             # 我的 Tab(P9):ProfileHomeView(身份卡:当前身份 + 多身份切换 sheet)
                         #   + 设置/编辑资料 + UsageView(A2 用量统计总览)
                         #   + BackupManagementView/BackupStore(A3 备份/导出闭环)
    Shared/              # 置顶/已读 UserDefaults 存储、鉴权头像加载(AvatarImageStore/CharacterAvatarView)
                         #   + IdentitySwitcherSheet(身份选择 sheet:我的页切换 / 伙伴主页「换个身份聊」共用)
                         #   + CharacterPickerSheet(伙伴选择 sheet:发现页多伙伴入口共用)
    Debug/DebugView.swift  # 临时调试界面,非正式 UI,已从主流程摘掉
    Info.plist           # 由 XcodeGen 生成,API_BASE_URL 经 $(API_BASE_URL) 注入
  BlackBoxTests/         # app target 单测(B4):ChatTree / 流式分段器 / ConversationTimeFormatter
  Packages/
    DesignSystem/        # 本地 SPM 包:颜色/排版 token + 共享组件(头像/按钮/空态/错误条/气泡)
    Networking/          # 本地 SPM 包:OpenAPI 生成代码 + token 生命周期 + SSE
    Persistence/         # 本地 SPM 包:SwiftData 缓存模型(纯模型层)
```

## 生成与构建

```bash
cd ios
xcodegen generate                                   # 生成 BlackBox.xcodeproj
xcodebuild -project BlackBox.xcodeproj -scheme BlackBox-Dev \
  -destination 'generic/platform=iOS Simulator' build
```

- scheme `BlackBox-Dev` / `BlackBox-Prod` 分别挂 `Configs/Dev.xcconfig` /
  `Configs/Prod.xcconfig`;`API_BASE_URL` 由 xcconfig 定义,经 Info.plist 的
  `API_BASE_URL = $(API_BASE_URL)` 注入,运行时从 `Bundle.main` 读取。
- app target 唯一远端 SPM 依赖:`gonzalezreal/swift-markdown-ui` 2.x
  (A1 日记详情 Markdown 渲染;首次构建需联网解析)。
- ATS:生成的 Info.plist 里统一开了 `NSAllowsLocalNetworking`(脚手架阶段,
  允许 http/localhost)。**Prod 上线前应移除并全量走 https。**
- bundle id `com.blackbox.app` 为占位;display name BlackBox。

## 契约更新流程

1. 在后端 worktree 重新生成契约:

   ```bash
   cd rust && cargo run -p blackbox-api-shell --bin dump-openapi \
     ../docs/backend-rust/openapi-mvp.json
   ```

2. 拷贝到本目录并同步进 Networking 包:

   ```bash
   cp docs/backend-rust/openapi-mvp.json ios/Contracts/openapi.json
   ios/Packages/Networking/scripts/sync-openapi.sh
   ```

3. 重新构建。生成代码由 build tool plugin 在每次构建时自动产出,不入库。

### 为什么 Networking 包里还有一份 openapi.json

Networking 是纯 SPM 包,OpenAPI 代码用 **build tool plugin**
(`swift-openapi-generator` 的 `OpenAPIGenerator`)在包内生成 —— 这是官方
推荐路径,纯 SPM 包没有 Xcode target 需要的 `SWIFT_PACKAGE_NAME` 坑。
但 SPM 插件沙箱只能读包目录内的文件,无法直接消费包外的
`ios/Contracts/openapi.json`,因此包内 `Sources/Networking/openapi.json`
是一份**派生拷贝**,由 `scripts/sync-openapi.sh` 同步;唯一事实来源是
`ios/Contracts/openapi.json`。相比 command plugin 预生成入库,build plugin
方案少了生成代码入库的 diff 噪音,代价是这一次拷贝同步。

## Packages/Networking

依赖(均 pin 到最新 major):

- `apple/swift-openapi-generator` 1.x(build tool plugin)
- `apple/swift-openapi-runtime` 1.x
- `apple/swift-openapi-urlsession` 1.x
- `kishikawakatsumi/KeychainAccess` 4.x

要点:

- `openapi-generator-config.yaml`:generate `types` + `client`,
  `accessModifier: public`(纯 SPM 库,生成代码需对 app target 可见)。
- `TokenStore`:access token 只存内存;refresh token 经 KeychainAccess 落
  Keychain(测试可用 `InMemoryRefreshTokenStorage` 替换)。
- `RefreshCoordinator`(actor):串行化刷新。后端 refresh token 一次性使用、
  零重放窗口,并发 401 只触发一次 refresh,其余调用者等待同一任务结果。
- `AuthMiddleware`(ClientMiddleware):注入 `Authorization: Bearer`;401 →
  串行刷新 → 用新 token 重放一次;refresh 失败(401/503)清空本地 token 并抛
  `APIError.unauthenticated`。
- `RunStreamer`:runs 端点 SSE 经 runtime 的 `asDecodedServerSentEvents()`
  逐帧消费,手工解析 JSON 信封(过滤 `[DONE]` 等非 JSON 终止符,heartbeat
  帧默认在解析层跳过);断线(传输错误/流意外结束且未收到 done/error/409
  still-in-progress)用**同一 Idempotency-Key 整体重放**,默认最多 2 次,
  退避 0.5s/1s,重放按 `event_id` 去重。每次重放前触发
  `RunStreamConfiguration.onReconnect`(或 `streamRun` 的 per-call
  `onReconnect` 参数),聊天页用它显示"连接中…";重放耗尽流以错误收尾,
  由上层展示"连接失败,点这里重试"。
- 消息写操作(波 3,P4 聊天页):`upsertMessage`(幂等,重开分支用)、
  `editMessage`(编辑并重新生成用)、`deleteMessage`、`deleteMessagesFrom`、
  `updateBranchHead`(分支切换)。`streamRun` 有 parts 版本(文本 + 图片),
  `userMessageId` / `assistantMessageId` / `idempotencyKey` 可显式传入以便
  手动重试复用;`MessagePart.text(_:)` / `.image(mediaId:displayURL:)`
  是 parts 构造帮手(图片线格式与 Web 端一致:展示 URL +
  `provider_metadata.blackbox.media_asset_id`)。
- 幂等:`createConversation` / `streamRun` / `uploadFile` / `upsertMessage`
  默认自动生成 UUID v4 作为 `Idempotency-Key`,可显式传入以便跨重试复用。
- `BlackBoxClient` 是对外门面,收敛所有错误为 `APIError`。

## Packages/Persistence

SwiftData(iOS 26)纯模型层,不含 sync 逻辑:

- `CachedConversation` / `CachedMessage`:字段对齐 openapi.json 的
  `ConversationResponse` / `StoredMessageResponse`(保持精简;消息 parts
  拍平为 `textContent`,metadata 存 JSON 字符串)。
- `CursorStore`:按列表类型(`listKey`)存 `next_cursor`。

## 集成测试

```bash
cd ios/Packages/Networking
swift build && swift test
# 或指定后端地址:
BLACKBOX_TEST_BASE_URL=http://127.0.0.1:8080 swift test
```

app target 纯函数单测(B4,BlackBoxTests target,挂进 BlackBox-Dev / BlackBox-Prod
scheme 的 test action):

```bash
cd ios
xcodebuild -project BlackBox.xcodeproj -scheme BlackBox-Dev \
  -destination 'platform=iOS Simulator,name=iPhone 17' test
```

`NetworkingTests/IntegrationTests.swift` 流程:register(随机邮箱)→
login → GET me → 建会话 → messages 列表(空)→ 发起 run 收 SSE 直到
done/error → logout → refresh 重放应 401。

- 后端不可达时 graceful skip(XCTSkip 并打印提示)。
- run 步骤在"无可用模型 preset"类 4xx 下单独 skip,但前面步骤必须全通。
- 波 2 起契约已含 characters 端点(list/create + 详情 get/patch/delete),
  测试前置数据走 `client.createCharacter` 生成代码。

## 契约再生成说明

characters 详情端点(`GET/PATCH/DELETE /api/v1/characters/{character_id}`)的
utoipa 注解曾缺失,波 2 一度在 vendored `Contracts/openapi.json` 手工补齐。
现已回源:`rust/crates/api-shell/src/public_api/characters.rs` 补上了三个 handler 的
`#[utoipa::path]` 注解和 `CharacterUpdateRequest` 的 `ToSchema` derive,契约由
`cargo run -p blackbox-api-shell --bin dump-openapi -- docs/backend-rust/openapi-mvp.json`
重新生成后同步回本文件。`CharacterUpdateRequest` 现在暴露 Rust 侧全部可补丁字段
(手工版只有 name / avatar_url / memory_enabled 三个);可空字段在 Swift 生成代码里
用 `encodeIfPresent`,nil = 缺失而非 null。

波 3 再次回源:`structured_messages.rs` 的五个消息写 handler(upsert / edit /
delete / delete-from / branches/head)补上了 `#[utoipa::path]` 注解与请求/响应体的
`ToSchema` derive(改动在 `BlackBox-backend-rust-only` worktree,未 commit),契约同样
由 dump-openapi 再生成后同步。

二期第一波回源:`ConversationUpdateRequest.generation_config` 原为 utoipa 对
`Option<T>` 派生的 `oneOf [null, GenerationConfigRequest]`,swift-openapi-generator
不支持 `null` 分支会把整个属性丢掉;Rust 侧改为
`#[schema(value_type = GenerationConfigRequest, required = false)]`(契约里是普通
`$ref` + 非必填,语义不变:省略保持,改 model_preset_id 时仍必须同请求携带),
契约由 dump-openapi 再生成后同步。

二期第二波回源(B5):`structured_messages.rs` 的 `GET /conversations/{id}/messages`
新增 `order` 查询参数(`MessageHistoryOrder` 枚举,`asc` 默认行为不变 / `desc`
从最新往回翻,cursor 编码不变);utoipa 的 IntoParams 不会自动把 query 枚举注册进
components,在 `public_api/openapi.rs` 显式加了 `components(schemas(MessageHistoryOrder))`。
契约由 dump-openapi 再生成后同步。

身份体系第二波回源(波 B):`user_profiles.rs` 的四个写 handler(create / update /
delete / set-default)补上了 `#[utoipa::path]` 注解,`UserProfileCreate` /
`UserProfileUpdate` 补 `ToSchema` derive(改动在 `BlackBox-backend-rust-only`
worktree,未 commit);`UserProfileUpdate` 的可空补丁字段(`Option<Option<T>>`)
沿用 `#[schema(value_type = Option<T>, required = false)]` 写法。删除语义写进
契约描述:不级联;默认身份 / 最后一个身份 / 仍绑会话返回 409。契约由
dump-openapi 再生成后同步(纯增量:新增 3 条 path + 2 个 schema)。

## 数据安全决策(A3)

手机端**刻意不提供 restore / import 的 UI**:`POST /data/restore` 与
`POST /data/import` 会用归档整体替换当前数据,是破坏性操作,误触成本高。
移动端只做备份列表 / 创建备份 / 导出 + 系统分享 sheet,恢复一律去 Web 端。
实现约束写在 `BlackBox/Profile/BackupStore.swift` 头注。

## 人格模板(A4)入口结构

层级:方案(scheme)→ 模板(template)→ 块(block);手机端只暴露模板 + 块
两层,角色走 `prompt_template_id` 直绑,不做 scheme 管理 UI。入口统一为:

- **查看**:聊天页长按消息"查看设定与消耗"弹层 → prompt 区(模板名 + 块列表
  含启用状态 + 内容摘要 + 估算字符数,只读);伙伴主页资料卡下"🧩 人格模板"行
  → 模板详情。
- **切换**:伙伴编辑页"人格模板"行 → 切换器弹层(chat scope 列表,选中即
  PATCH 直绑,成功 toast);弹层内有"管理模板"行进模板管理。
- **管理/编辑**:我的 Tab → "人格模板"行 → 模板列表(scope 分段:聊天/日记/
  动态)→ 模板详情 = 块编辑器(增删改 / enabled 开关即时生效 / "排序"拖拽
  全量 reorder / render-preview 预览弹层)。

契约语义(openapi-mvp.md §12)在 UI 上的表达:

- 默认模板(is_default)只读:详情页横幅说明 + "复制一份再改"出口
  (duplicate 后原地切到副本);列表行不给出删除滑动操作,并注明"默认模板
  不可删除"。
- 删除模板二次确认;绑定中的模板在确认文案里说明"删除后这些伙伴恢复默认
  模板";被拒(403/409)行内给原因,不弹窗。
- 三态字段:PATCH `prompt_template_id` 省略 = 保持;生成客户端对可空字段用
  encodeIfPresent,发不出显式 null,因此"恢复默认" = 在切换器里选回默认
  模板(显式绑定默认 id),语义等价。
- 首次 list 由服务端自动补齐各 scope 默认模板,客户端不做兜底创建。
