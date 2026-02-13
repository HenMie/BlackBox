[Root](../CLAUDE.md) > **e2e**

# E2E Module

BlackBox 端到端测试模块基于 Playwright 1.50，覆盖全部核心用户场景，
使用 Page Object 模式和自定义 auth fixture 实现测试隔离与复用。

## 模块职责

- 对已运行的完整栈（Docker infra + backend + frontend）进行端到端回归测试
- 验证用户交互流程：认证、聊天、角色、记忆、贴纸、媒体、社交、日历、设置、备份、Token 统计等
- 提供 CI 友好的配置（retries、parallel workers、trace/screenshot/video on failure）

## 入口与启动

- 配置文件：`playwright.config.ts`
  - `testDir: "./tests"`
  - `baseURL: "http://localhost:3000"`
  - 两个 project：`chromium`（排除 full-flow）、`full-flow`（独立运行，无重试）
  - `webServer` 自动启动 Docker infra + backend + frontend
- Fixture：`fixtures/auth.fixture.ts`
  - 通过 API 自动注册测试用户、配置 LLM provider/model/preset/scheme/character/conversation
  - 提供 `authenticatedPage`、`authToken`、`testCharacterId`、`testConversationId`、`testMomentId`
  - 使用缓存避免重复 bootstrap

常用命令：

```bash
cd e2e
npx playwright test            # 运行所有测试
npx playwright test --headed   # 有头模式
npx playwright test --ui       # UI 模式
npx playwright show-report     # 查看报告
# 或
make test-e2e
```

## 测试清单（15 个 spec 文件）

| Spec 文件 | 覆盖场景 |
|-----------|---------|
| `auth.spec.ts` | 注册、登录、Token 刷新 |
| `backup.spec.ts` | 数据导出、导入、恢复 |
| `calendar.spec.ts` | 纪念日 CRUD、月历视图 |
| `characters.spec.ts` | 角色创建、编辑、删除 |
| `chat.spec.ts` | 消息发送、流式回复、分支、重新生成 |
| `full-flow.spec.ts` | 完整端到端流程（独立 project，无重试） |
| `media.spec.ts` | 媒体上传、查看、删除 |
| `memory.spec.ts` | 记忆表 CRUD、可见性配置 |
| `model-presets.spec.ts` | 模型预设 CRUD |
| `navigation.spec.ts` | 页面导航、路由守卫 |
| `prompts.spec.ts` | 提示词模板编辑 |
| `settings.spec.ts` | 设置页面交互 |
| `social.spec.ts` | 日记/动态（社交页） |
| `stickers.spec.ts` | 贴纸包管理、贴纸搜索 |
| `tokens.spec.ts` | Token 用量统计查看 |

## Page Object（6 个）

| 文件 | 封装页面 |
|------|---------|
| `login.page.ts` | 登录页 |
| `register.page.ts` | 注册页 |
| `settings.page.ts` | 设置页 |
| `character-edit.page.ts` | 角色编辑页 |
| `chat.page.ts` | 聊天主页 |
| `social.page.ts` | 社交页（日记/动态） |

## 关键依赖与配置

- `@playwright/test ^1.50.0`（唯一依赖）
- Chromium 浏览器（由 Playwright 管理）
- 测试超时：120s（全局）、20s（expect）、20s（action）、45s（navigation）
- CI 模式：1 worker、1 retry；本地：2 workers、0 retry
- 失败时保留：screenshot + video + trace

## 目录概览

```text
e2e/
├── playwright.config.ts   # Playwright 配置
├── package.json           # 依赖声明
├── fixtures/
│   └── auth.fixture.ts    # 认证 bootstrap fixture
├── pages/ (6)             # Page Object 模式
│   ├── login.page.ts
│   ├── register.page.ts
│   ├── settings.page.ts
│   ├── character-edit.page.ts
│   ├── chat.page.ts
│   └── social.page.ts
├── tests/ (15)            # Spec 文件
│   ├── auth.spec.ts
│   ├── backup.spec.ts
│   ├── calendar.spec.ts
│   ├── characters.spec.ts
│   ├── chat.spec.ts
│   ├── full-flow.spec.ts
│   ├── media.spec.ts
│   ├── memory.spec.ts
│   ├── model-presets.spec.ts
│   ├── navigation.spec.ts
│   ├── prompts.spec.ts
│   ├── settings.spec.ts
│   ├── social.spec.ts
│   ├── stickers.spec.ts
│   └── tokens.spec.ts
└── test-results/          # 测试产物（git 忽略）
```

## 常见问题 (FAQ)

- **Q: 如何跳过 webServer 自动启动？** A: 确保 infra + backend + frontend 已手动运行，Playwright 会检测 `reuseExistingServer: true`。
- **Q: full-flow 为何独立 project？** A: full-flow 是串行完整流程测试，不适用 retries，需单独运行。
- **Q: auth fixture 如何避免用户冲突？** A: 每次 bootstrap 使用 `Date.now() + random` 后缀生成唯一 email。

## Changelog

| Date | Action | Details |
|------|--------|---------|
| 2026-02-14 | Created | 初始创建：15 spec 文件、6 page objects、1 auth fixture；记录 Playwright 配置与 webServer 策略 |
