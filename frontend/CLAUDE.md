[Root](../CLAUDE.md) > **frontend**

# Frontend Module

BlackBox 前端模块基于 Next.js 16 App Router，负责认证、聊天、社交、
设置、日历、国际化、PWA 和交互体验。

## 模块职责

- 通过 REST API 与后端通信
- 管理 JWT 与自动刷新
- 通过 SSE 驱动流式聊天
- 提供桌面端/移动端一致体验

## 入口与启动

- 入口布局：`src/app/layout.tsx`
- 首页：`src/app/page.tsx`
- 配置文件：`next.config.ts`
  - `output: "standalone"`
  - `/api/:path*` -> `http://localhost:8000/api/:path*`

常用命令：

```bash
npm run dev
npm run build
npm run start
```

说明：Docker 镜像运行命令为 `node server.js`（standalone 输出）。

## 页面路由（App Router）

| 路由 | 页面文件 | 说明 |
|------|----------|------|
| `/` | `src/app/page.tsx` | 聊天主页面 |
| `/auth/login` | `src/app/auth/login/page.tsx` | 登录 |
| `/auth/register` | `src/app/auth/register/page.tsx` | 注册 |
| `/admin` | `src/app/admin/page.tsx` | 管理面板（统计概览、审计日志） |
| `/admin/logs` | `src/app/admin/logs/page.tsx` | 审计日志详情（分页、筛选） |
| `/admin/users` | `src/app/admin/users/page.tsx` | 用户管理（CRUD、状态切换） |
| `/admin/model-presets` | `src/app/admin/model-presets/page.tsx` | 模型方案管理（管理员 CRUD） |
| `/social` | `src/app/social/page.tsx` | 社交页（日记/动态） |
| `/settings` | `src/app/settings/page.tsx` | 设置总览 |
| `/settings/prompts` | `src/app/settings/prompts/page.tsx` | 提示词设置 |
| `/settings/tokens` | `src/app/settings/tokens/page.tsx` | Token 使用统计 |
| `/settings/stickers` | `src/app/settings/stickers/page.tsx` | 贴纸设置 |
| `/settings/profiles` | `src/app/settings/profiles/page.tsx` | 用户档案管理（多 persona） |
| `/settings/characters/[id]` | `src/app/settings/characters/[id]/page.tsx` | 角色详情设置 |

当前不存在独立 `/diary` 与 `/moments` 页面目录，统一在 `/social` 内承载。

## 关键实现

- API 客户端：`src/lib/api.ts`
  - 基于 `NEXT_PUBLIC_API_URL`（默认 `/api`）
  - 401 自动刷新 token 并重试
- 登录/注册错误处理：`src/lib/login-error.ts`
  - 类型化错误键（`LoginErrorKey` / `RegisterErrorKey`）
  - 根据 HTTP 状态码和错误消息映射到 i18n 键
- SSE 客户端：`src/lib/sse.ts`
  - 使用 `fetch + ReadableStream` 解析 SSE（POST）
- 状态管理：`src/stores/chat-store.ts`（Zustand）
- 国际化：`src/i18n/request.ts` + `messages/*.json`
  - 语言：`zh-CN`（默认）、`en`
- PWA：`public/manifest.json`、`public/sw.js`、`src/components/sw-registrar.tsx`

## Hooks（25 个）

| Hook 文件 | 职责 |
|-----------|------|
| `use-admin.ts` | 管理面板（统计、审计日志、用户管理） |
| `use-admin-guard.ts` | 管理员权限守卫 |
| `use-admin-model-presets.ts` | 管理员模型方案 CRUD |
| `use-auth-guard.ts` | 认证守卫 |
| `use-auto-fill-config.ts` | 自动表格填充配置 |
| `use-auto-table-fill.ts` | 自动表格填充触发 |
| `use-backup.ts` | 数据备份/恢复 |
| `use-calendar.ts` | 日历/纪念日 |
| `use-characters.ts` | 角色管理 |
| `use-diary.ts` | 日记数据 |
| `use-media.ts` | 媒体上传/列表 |
| `use-memory.ts` | 记忆表 CRUD |
| `use-model-presets.ts` | 模型预设只读访问与验证 |
| `use-moments.ts` | 动态 feed |
| `use-prompt-schemes.ts` | 提示词方案 |
| `use-prompt-variables.ts` | 提示词变量定义与预览 |
| `use-prompts.ts` | 提示词模板 |
| `use-providers.ts` | LLM 提供商凭证 |
| `use-pwa-install.ts` | PWA 安装提示 |
| `use-relative-time.ts` | 相对时间格式化 |
| `use-stickers.ts` | 贴纸管理 |
| `use-table-fill.ts` | 表格填充 |
| `use-table-scheme.ts` | 表格方案管理 |
| `use-token-usage.ts` | Token 用量统计 |
| `use-user-profiles.ts` | 用户档案管理 |

## 组件结构（63 个非 UI 业务组件 + 22 个 UI 组件）

### 聊天组件 (`components/chat/`)
`chat-input`, `content-block`, `message-item`, `message-list`, `branch-navigator`, `image-gen-placeholder`, `markdown-renderer`, `prompt-inspector`, `scheme-model-warning`

- `markdown-renderer`：基于 Streamdown 的 Markdown 渲染器，支持代码高亮、CJK 优化、SillyTavern 风格引号高亮、图像生成占位符
- `scheme-model-warning`：当角色绑定的 prompt scheme 缺少 model preset 时，主动向用户展示警告
- `prompt-inspector`：查看完整 LLM 提示词分解（系统提示、记忆上下文、用户消息等各部分）

### 记忆组件 (`components/memory/`)
`memory-form-base`, `memory-table-view`, `memory-audit-log`, `memory-visibility-config`, `memory-vector-viewer`, `json-field-editor`, `scheme-editor`, `table-fill-panel`, `table-fill-preview`, `table-scheme-editor`, `forms/` (6 种表单)

### 提示词组件 (`components/prompts/`)
`highlight-textarea`, `variable-injector`, `variable-picker`, `inline-block-card`, `prompt-sidebar`, `prompt-preview`, `prompt-canvas`, `editor-header`

### 设置组件 (`components/settings/`)
`model-preset-dialog`, `model-preset-section`

### 通用组件
`app-layout`, `character-dialog`, `character-sidebar`, `contact-list`, `diary`, `file-uploader`, `image-lightbox`, `locale-switcher`, `memory-drawer`, `memory-hud`, `memory-status-strip`, `moment-card`, `moments-feed`, `motion`, `prompt-scheme-selector`, `scheme-impact-warning`, `sticker-grid`, `sticker-picker`, `sw-registrar`, `theme-provider`, `theme-toggle`, `token-display`, `token-stats-cards`, `token-ledger-table`, `token-usage-chart`, `avatar-uploader`, `anniversary-calendar`, `empty-state`

### UI 组件 (`components/ui/`, 22 个)
`alert-dialog`, `avatar`, `badge`, `button`, `card`, `checkbox`, `collapsible`, `dialog`, `dropdown-menu`, `input`, `label`, `popover`, `scroll-area`, `select`, `separator`, `sheet`, `skeleton`, `switch`, `table`, `tabs`, `textarea`, `tooltip`

## 依赖与脚本

核心依赖（节选）：

- `next` 16.1.6、`react` 19.2.3、`typescript` 5
- `zustand` 5、`next-intl` 4、`next-themes`
- `framer-motion` 12、`@tiptap/*` 3、`@dnd-kit/*`
- `streamdown`（Markdown 渲染）、`@streamdown/code`、`@streamdown/cjk`
- `@tanstack/react-virtual`、`radix-ui`、`sonner`、`lucide-react`

脚本：

- `npm run dev`
- `npm run build`
- `npm run start`
- `npm run lint`
- `npm run test` / `npm run test:watch` / `npm run test:coverage`

## 测试与质量

- 框架：Vitest 4 + Testing Library + jsdom + MSW 2 (API mocking)
- 测试目录：`frontend/tests/`
- 33 个测试文件，覆盖：
  - **Lib 测试** (4)：api, auth, sse, login-error
  - **Hooks 测试** (14)：backup, calendar, characters, diary, media, memory, model-presets, moments, prompts, prompt-variables, providers, stickers, token-usage, user-profiles
  - **Store 测试** (1)：chat-store
  - **组件测试** (14)：chat (6: message-item, chat-input, branch-navigator, message-list, content-block, markdown-renderer), contact-list, diary, locale-switcher, memory-hud, moment-card, moments-feed, sticker-picker, token-usage-chart
- Mock 服务器：`tests/mocks/server.ts` + `tests/mocks/handlers.ts`
- 测试 setup：`tests/setup.ts`

常用命令：

```bash
cd frontend
npm test
# 或
make test-frontend
```

## 目录概览

```text
frontend/
├── src/
│   ├── app/          # 14 页面路由
│   ├── components/   # 63 业务组件 + 22 UI 组件
│   ├── hooks/        # 24 数据 hooks
│   ├── stores/       # Zustand store
│   ├── lib/          # 5 工具模块 (api, auth, sse, login-error, utils)
│   └── i18n/         # 国际化配置
├── messages/         # zh-CN.json, en.json
├── public/           # 静态资源 + PWA
├── tests/            # 33 测试文件
├── package.json
├── next.config.ts
├── vitest.config.ts
├── tsconfig.json
├── eslint.config.mjs
└── Dockerfile
```

## Changelog

| Date | Action | Details |
|------|--------|---------|
| 2026-02-15 | Updated | 重大更新：新增管理面板 3 页面（admin, admin/logs, admin/users）+ 用户档案页（settings/profiles），移除独立记忆设置页；hooks 17→24（+7：use-admin, use-admin-guard, use-auto-fill-config, use-auto-table-fill, use-prompt-variables, use-table-scheme, use-user-profiles）；业务组件 59→63（+prompt-inspector, memory-vector-viewer, scheme-editor, table-fill-panel, table-scheme-editor, variable-picker；- memory-manager, table-fill-button）；测试 31→33（+use-prompt-variables, use-user-profiles） |
| 2026-02-14 | Updated | 增量更新：新增聊天组件 `markdown-renderer`（Streamdown Markdown 渲染 + 引号高亮）和 `scheme-model-warning`（prompt scheme 缺模型预设警告）；新增 UI 组件 `alert-dialog`；hooks 计数修正为 17；组件精确统计为 59 业务 + 22 UI；测试修正为 31 个文件（组件测试 14：+1 markdown-renderer）；新增 streamdown 依赖 |
| 2026-02-12 | Updated | 全量重扫：hooks 更新至 16 个（新增 use-calendar, use-table-fill, use-model-presets, use-prompt-schemes, use-auth-guard, use-relative-time, use-pwa-install）；组件更新（新增 settings/、anniversary-calendar、empty-state 等）；lib 新增 login-error.ts；测试更新（新增 login-error, calendar, characters, chat-store 等）；完善组件分类 |
| 2026-02-11 | Updated | 同步到最新代码状态：修正路由清单（含 settings 子路由）、移除独立 diary/moments 页面描述、修正 API rewrite 地址、补充 Vitest 测试现状与命令 |
| 2026-02-10 | Updated | 补充社交页面、i18n、PWA、新组件与 hooks 文档 |
| 2026-02-09 | Created | 初始扫描与文档建立 |
