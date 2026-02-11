[Root](../CLAUDE.md) > **frontend**

# Frontend Module

BlackBox 前端模块基于 Next.js 16 App Router，负责认证、聊天、社交、
设置、国际化、PWA 和交互体验。

## 🎯 模块职责

- 通过 REST API 与后端通信
- 管理 JWT 与自动刷新
- 通过 SSE 驱动流式聊天
- 提供桌面端/移动端一致体验

## 🚀 入口与启动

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

## 🧭 页面路由（App Router）

| 路由 | 页面文件 | 说明 |
|------|----------|------|
| `/` | `src/app/page.tsx` | 聊天主页面 |
| `/auth/login` | `src/app/auth/login/page.tsx` | 登录 |
| `/auth/register` | `src/app/auth/register/page.tsx` | 注册 |
| `/social` | `src/app/social/page.tsx` | 社交页（日记/动态） |
| `/settings` | `src/app/settings/page.tsx` | 设置总览 |
| `/settings/prompts` | `src/app/settings/prompts/page.tsx` | 提示词设置 |
| `/settings/tokens` | `src/app/settings/tokens/page.tsx` | Token 使用统计 |
| `/settings/stickers` | `src/app/settings/stickers/page.tsx` | 贴纸设置 |
| `/settings/memory` | `src/app/settings/memory/page.tsx` | 记忆设置 |
| `/settings/characters/[id]` | `src/app/settings/characters/[id]/page.tsx` | 角色详情设置 |

当前不存在独立 `/diary` 与 `/moments` 页面目录，统一在 `/social` 内承载。

## 🧠 关键实现

- API 客户端：`src/lib/api.ts`
  - 基于 `NEXT_PUBLIC_API_URL`（默认 `/api`）
  - 401 自动刷新 token 并重试
- SSE 客户端：`src/lib/sse.ts`
  - 使用 `fetch + ReadableStream` 解析 SSE（POST）
- 状态管理：`src/stores/chat-store.ts`（Zustand）
- 国际化：`src/i18n/request.ts` + `messages/*.json`
  - 语言：`zh-CN`（默认）、`en`
- PWA：`public/manifest.json`、`public/sw.js`、`src/components/sw-registrar.tsx`

## 🧱 依赖与脚本

核心依赖（节选）：

- `next` 16.1.6、`react` 19.2.3、`typescript` 5
- `zustand`、`next-intl`、`next-themes`
- `framer-motion`、`@tiptap/*`、`@dnd-kit/*`

脚本：

- `npm run dev`
- `npm run build`
- `npm run start`
- `npm run lint`
- `npm run test` / `npm run test:watch` / `npm run test:coverage`

## 🧪 测试与质量

- 已配置 Vitest + Testing Library + jsdom + msw
- 测试目录：`frontend/tests`
- 覆盖组件、hooks、stores、lib

常用命令：

```bash
cd frontend
npm test
```

或在仓库根目录：

```bash
make test-frontend
```

## 📁 目录概览（简版）

```text
frontend/
├── src/
│   ├── app/
│   ├── components/
│   ├── hooks/
│   ├── stores/
│   ├── lib/
│   └── i18n/
├── messages/
├── public/
├── tests/
├── package.json
├── next.config.ts
└── Dockerfile
```

## Changelog

| Date | Action | Details |
|------|--------|---------|
| 2026-02-11 | Updated | 同步到最新代码状态：修正路由清单（含 settings 子路由）、移除独立 diary/moments 页面描述、修正 API rewrite 地址、补充 Vitest 测试现状与命令 |
| 2026-02-10 | Updated | 补充社交页面、i18n、PWA、新组件与 hooks 文档 |
| 2026-02-09 | Created | 初始扫描与文档建立 |
