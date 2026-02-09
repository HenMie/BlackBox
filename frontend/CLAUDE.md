[Root](../CLAUDE.md) > **frontend**

# Frontend Module

Next.js 16 (App Router) single-page application for BlackBox. Provides authentication, AI character management, streaming chat with branching and image generation, memory management, media upload, sticker system, prompt template editor, social features (diary calendar + moments feed), token usage tracking, data backup, settings, and full i18n support (Chinese/English).

## Module Role

Client-side application that communicates exclusively with the backend REST API. Handles JWT token management, SSE streaming for real-time chat, and provides a responsive UI (mobile + desktop) built with shadcn/ui components, Framer Motion transitions, and a warm ambient dark theme.

## Entry & Startup

- **Entry point**: `src/app/layout.tsx` -- root layout with Geist fonts, NextIntlClientProvider, ThemeProvider, ServiceWorkerRegistrar
- **Home page**: `src/app/page.tsx` -- auth guard, redirects unauthenticated users to `/auth/login`
- **Config**: `next.config.ts` -- standalone output, rewrites `/api/*` to `http://localhost:8000/*`, next-intl plugin
- **Dev command**: `npm run dev` (port 3000)
- **Build command**: `npm run build` + `node server.js` (standalone output)
- **Dockerfile**: Multi-stage Node 20-alpine (deps -> builder -> runner)

## Routes (App Router)

| Route | Page File | Description |
|-------|-----------|-------------|
| `/` | `src/app/page.tsx` | Home -- chat interface with auth guard, ContactList + MessageList |
| `/auth/login` | `src/app/auth/login/page.tsx` | Login form |
| `/auth/register` | `src/app/auth/register/page.tsx` | Registration form |
| `/social` | `src/app/social/page.tsx` | Unified social page with tabs: Moments feed + Diary calendar |
| `/diary` | `src/app/diary/page.tsx` | Redirect to `/social` |
| `/moments` | `src/app/moments/page.tsx` | Redirect to `/social` |
| `/settings` | `src/app/settings/page.tsx` | API keys + model assignment |
| `/settings/prompts` | `src/app/settings/prompts/page.tsx` | Prompt template management + block editor |

Auth pages share a layout: `src/app/auth/layout.tsx`.

## Navigation Architecture

The app uses `AppLayout` (`src/components/app-layout.tsx`) for all authenticated pages:

- **Desktop**: Vertical icon nav rail (left sidebar) with tabs: Messages, Social, Settings + logout/theme toggle
- **Mobile**: Bottom tab bar with the same three tabs, plus a back button header for chat view
- Tab routing: `/` = messages, `/social` (and `/diary`, `/moments`) = social, `/settings` = settings
- The `/social` page has an inner sub-tab bar (Moments / Diary) and an Instagram Stories-style character avatar row

## External Interfaces

### API Client (`src/lib/api.ts`)

- `api<T>(path, options)` -- generic fetch wrapper with auto-auth and token refresh
- Auto-prepends `NEXT_PUBLIC_API_URL` (or `/api`) to paths
- On 401: attempts token refresh via `/v1/auth/refresh`, then retries (deduplicates concurrent refreshes)
- Throws `ApiError` with status code and message

### SSE Client (`src/lib/sse.ts`)

- `connectSSE(path, body, options)` -- POST-based SSE streaming
- Uses `fetch` + `ReadableStream` (not browser `EventSource` which only supports GET)
- Parses `event:`, `data:`, `id:` fields manually
- Returns `AbortController` for cancellation
- Handles `image_job` SSE events for inline image generation status

### Auth Utilities (`src/lib/auth.ts`)

- Token storage in `localStorage` (`blackbox_access_token`, `blackbox_refresh_token`)
- `getAccessToken()`, `setTokens()`, `clearTokens()`, `isAuthenticated()`

## Internationalization (i18n)

- **Library**: next-intl 4.8
- **Locales**: `zh-CN` (default), `en`
- **Detection**: Cookie-based (`locale` cookie), fallback to `zh-CN`
- **Config**: `src/i18n/request.ts` -- getRequestConfig reads cookie, imports message JSON
- **Message files**: `messages/zh-CN.json`, `messages/en.json`
- **Usage**: `useTranslations("namespace")` hook in client components
- **Switcher**: `src/components/locale-switcher.tsx`

## Key Dependencies & Configuration

**Dependencies** (`package.json`):
- `next 16.1.6`, `react 19.2.3`, `react-dom 19.2.3`
- `zustand 5.0.11` -- global state management
- `next-intl 4.8.2` -- internationalization
- `next-themes 0.4.6` -- dark/light theme (class-based, default dark)
- `framer-motion 12.34.0` -- page transitions and animations
- `@dnd-kit/core 6.3.1`, `@dnd-kit/sortable 10.0.0` -- drag-and-drop for prompt blocks
- `@tanstack/react-virtual 3.13.18` -- virtualized lists
- `@tiptap/react 3.19.0`, `@tiptap/starter-kit`, `@tiptap/pm`, `@tiptap/extension-placeholder` -- rich text editor for chat input
- `radix-ui 1.4.3` -- UI primitives (via shadcn/ui)
- `lucide-react` -- icons
- `class-variance-authority`, `clsx`, `tailwind-merge` -- styling utilities

**Dev Dependencies**:
- `tailwindcss 4`, `@tailwindcss/postcss`, `tw-animate-css`
- `typescript 5`, `eslint 9` + `eslint-config-next`
- `shadcn 3.8.4` -- component scaffolding CLI

**Config Files**:
- `tsconfig.json` -- TypeScript config with `@/` path alias for `src/`
- `components.json` -- shadcn/ui configuration
- `eslint.config.mjs` -- ESLint flat config
- `postcss.config.mjs` -- PostCSS with Tailwind
- `.env.local` -- `NEXT_PUBLIC_API_URL`

## Component Architecture

### State Management

| Store | File | State |
|-------|------|-------|
| Chat Store | `src/stores/chat-store.ts` | conversations, messages, streaming state, image job state, token usage, SSE event handling |

The chat store (Zustand) handles:
- Conversation list loading & creation
- Message CRUD (send, regenerate, edit, delete)
- Branch switching
- Optimistic updates for sent messages
- SSE event dispatching (message_start, content_chunk, token_usage, image_job, error, done)
- Image generation job tracking per job_id
- Abort controller for stream cancellation

### Custom Hooks

| Hook | File | Purpose |
|------|------|---------|
| `useCharacters` | `src/hooks/use-characters.ts` | Fetch/refresh AI characters list |
| `useMemory` | `src/hooks/use-memory.ts` | Memory table CRUD |
| `useMedia` | `src/hooks/use-media.ts` | Media upload/list |
| `useProviders` | `src/hooks/use-providers.ts` | Provider credentials + model profiles |
| `useStickers` | `src/hooks/use-stickers.ts` | Sticker packs/stickers |
| `usePrompts` | `src/hooks/use-prompts.ts` | Prompt templates + blocks CRUD |
| `useDiaryEntry` / `useDiaryDates` | `src/hooks/use-diary.ts` | Diary entry fetch by date, dates list by month |
| `useMoments` | `src/hooks/use-moments.ts` | Moments feed data |
| `useTokenUsage` | `src/hooks/use-token-usage.ts` | Token usage history + summary |
| `useBackup` | `src/hooks/use-backup.ts` | Export/import/restore operations |

### UI Components

| Component | File | Description |
|-----------|------|-------------|
| **Layout** | | |
| `app-layout.tsx` | `src/components/` | Main app shell with desktop sidebar, mobile bottom nav, ambient glow background |
| `motion.tsx` | `src/components/` | Framer Motion `PageTransition` wrapper |
| `theme-provider.tsx` | `src/components/` | next-themes provider (class-based, default dark) |
| `theme-toggle.tsx` | `src/components/` | Dark/light mode toggle button |
| `locale-switcher.tsx` | `src/components/` | Language switcher (zh-CN / en) |
| `sw-registrar.tsx` | `src/components/` | Service worker registration for PWA |
| **Chat** | | |
| `chat-input.tsx` | `src/components/chat/` | Rich text input with Tiptap, sticker picker, file upload |
| `content-block.tsx` | `src/components/chat/` | Renders message content (text, stickers, media, image gen placeholders) |
| `message-item.tsx` | `src/components/chat/` | Single message row with actions (edit, regen, delete) |
| `message-list.tsx` | `src/components/chat/` | Scrollable virtualized message list |
| `branch-navigator.tsx` | `src/components/chat/` | Branch switching UI |
| `image-gen-placeholder.tsx` | `src/components/chat/` | Placeholder UI for in-progress image generation |
| **Contacts & Characters** | | |
| `contact-list.tsx` | `src/components/` | Conversation list with character avatars, create/select conversations |
| `character-sidebar.tsx` | `src/components/` | Character list panel |
| `character-dialog.tsx` | `src/components/` | Character create/edit dialog |
| **Memory** | | |
| `memory-hud.tsx` | `src/components/` | Memory overview heads-up display |
| `memory-drawer.tsx` | `src/components/` | Slide-out memory editor |
| **Media** | | |
| `file-uploader.tsx` | `src/components/` | File upload component |
| `image-lightbox.tsx` | `src/components/` | Image preview overlay |
| **Stickers** | | |
| `sticker-picker.tsx` | `src/components/` | Sticker selection popover |
| `sticker-grid.tsx` | `src/components/` | Grid display of stickers |
| **Social** | | |
| `diary.tsx` | `src/components/` | DiaryCalendar (month view with highlighted dates) + DiaryEntryView (rendered entry) |
| `moments-feed.tsx` | `src/components/` | Scrollable moments feed with load-more |
| `moment-card.tsx` | `src/components/` | Individual moment card with like/comment UI |
| **Prompts** | | |
| `prompt-canvas.tsx` | `src/components/` | Drag-and-drop prompt block editor |
| **Token Usage** | | |
| `token-display.tsx` | `src/components/` | Inline token usage display (provider + model + tokens) |
| `token-usage-chart.tsx` | `src/components/` | Token usage chart/visualization |
| **shadcn/ui** | `src/components/ui/` | button, input, card, label, dialog, select, avatar, separator, textarea, scroll-area, sheet, switch, badge, tabs, popover (16 components) |

## Data Model (Client-Side Types)

Main types defined in stores and hooks:

```typescript
// Chat Store (src/stores/chat-store.ts)
interface Conversation { id, character_id, title, status, created_at, updated_at }
interface Message { id, conversation_id, parent_id, regen_group_id, role, content, is_active, is_deleted, metadata, media, created_at }
interface MediaAttachment { id, media_asset_id, mime_type, filename, display_order }
interface ImageJobState { status: "pending"|"running"|"completed"|"failed", url?, width?, height?, error? }
interface SendMessagePayload { content?, parent_id?, sticker_id?, media_asset_ids? }

// Diary Hook (src/hooks/use-diary.ts)
interface DiaryEntry { id, user_id, character_id, entry_date, content, scope, created_at }
```

## PWA Support

- `public/manifest.json` -- Web app manifest
- `public/sw.js` -- Service worker
- `src/components/sw-registrar.tsx` -- Registers service worker on mount
- Apple Web App meta tags set in root layout

## Test & Quality

- **Tests**: None. No test files, test directories, or test framework configured.
- **Linting**: ESLint 9 with `eslint-config-next` (`npm run lint`)
- **Type checking**: TypeScript strict mode via tsconfig

## FAQ

- **Q: How does the frontend proxy API requests in development?**
  A: `next.config.ts` uses `rewrites()` to proxy `/api/*` to `http://localhost:8000/*`.

- **Q: How does SSE streaming work on the frontend?**
  A: `connectSSE()` sends a POST with `Accept: text/event-stream`, reads the response body with a `ReadableStream` reader, and manually parses SSE frames. The chat store's `handleSSEEvent` function dispatches events to update streaming state, including `image_job` events.

- **Q: How is authentication managed?**
  A: Tokens stored in localStorage. The `api()` wrapper auto-attaches Bearer token and transparently refreshes on 401 (with deduplication). The home page and AppLayout both redirect unauthenticated users to `/auth/login`.

- **Q: How does the social page work?**
  A: `/social` is a unified page with two sub-tabs (Moments and Diary). `/diary` and `/moments` both redirect to `/social`. The page shows an Instagram Stories-style character avatar row for character selection, then either a moments feed or a diary calendar view depending on the active tab.

- **Q: How does i18n work?**
  A: next-intl reads a `locale` cookie (set by `locale-switcher.tsx`). The server-side `getRequestConfig` loads the corresponding message JSON file. Client components use `useTranslations("namespace")` for translation keys.

- **Q: How does image generation display in chat?**
  A: The chat store tracks `imageJobs` by job_id. When `image_job` SSE events arrive, the store updates job status. `image-gen-placeholder.tsx` renders a loading/completed/failed state. On completion, the image URL is displayed inline.

## Related Files

```
frontend/
  src/
    app/                    # Next.js App Router pages
      auth/                 # Login + Register (shared layout)
      diary/                # Redirect to /social
      moments/              # Redirect to /social
      social/               # Unified social page (moments + diary tabs)
      settings/             # Settings + Prompts
      layout.tsx            # Root layout (i18n, theme, SW)
      page.tsx              # Home (chat interface)
      globals.css           # Global styles (Tailwind 4)
    components/
      ui/                   # shadcn/ui primitives (16 components)
      chat/                 # Chat UI components (6 files)
      *.tsx                 # Feature components (26 files)
    hooks/                  # Custom data hooks (10 files)
    stores/                 # Zustand stores (chat-store.ts)
    lib/                    # Utilities (api, auth, sse, utils)
    i18n/                   # i18n config (request.ts)
  messages/                 # Translation files (zh-CN.json, en.json)
  public/                   # Static assets (SVGs, manifest.json, sw.js)
  package.json
  tsconfig.json
  next.config.ts
  Dockerfile
  .dockerignore
```

## Changelog

| Date | Action | Details |
|------|--------|---------|
| 2026-02-10 | Updated | Added social page (/social with moments+diary tabs), i18n (next-intl zh-CN/en), 4 new hooks (diary, moments, token-usage, backup), new components (app-layout, contact-list, diary, moments-feed, moment-card, locale-switcher, token-display, token-usage-chart, motion, image-gen-placeholder, chat-input), Tiptap editor, framer-motion, PWA support, navigation architecture docs |
| 2026-02-09 | Created | Initial scan and documentation |
