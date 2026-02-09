[Root](../CLAUDE.md) > **frontend**

# Frontend Module

Next.js 16 (App Router) single-page application for BlackBox. Provides authentication, AI character management, streaming chat with branching, memory management, media upload, sticker system, prompt template editor, and settings.

## Module Role

Client-side application that communicates exclusively with the backend REST API. Handles JWT token management, SSE streaming for real-time chat, and provides a responsive UI built with shadcn/ui components.

## Entry & Startup

- **Entry point**: `src/app/layout.tsx` -- root layout with Geist fonts, metadata title "BlackBox"
- **Home page**: `src/app/page.tsx` -- auth guard, redirects unauthenticated users to `/auth/login`
- **Config**: `next.config.ts` -- standalone output, rewrites `/api/*` to `http://localhost:8000/*`
- **Dev command**: `npm run dev` (port 3000)
- **Build command**: `npm run build` + `node server.js` (standalone output)
- **Dockerfile**: Multi-stage Node 20-alpine (deps -> builder -> runner)

## Routes (App Router)

| Route | Page File | Description |
|-------|-----------|-------------|
| `/` | `src/app/page.tsx` | Home with auth guard |
| `/auth/login` | `src/app/auth/login/page.tsx` | Login form |
| `/auth/register` | `src/app/auth/register/page.tsx` | Registration form |
| `/settings` | `src/app/settings/page.tsx` | API keys + model assignment |
| `/settings/prompts` | `src/app/settings/prompts/page.tsx` | Prompt template management + block editor |

Auth pages share a layout: `src/app/auth/layout.tsx`.

## External Interfaces

### API Client (`src/lib/api.ts`)

- `api<T>(path, options)` -- generic fetch wrapper with auto-auth and token refresh
- Auto-prepends `NEXT_PUBLIC_API_URL` (or `/api`) to paths
- On 401: attempts token refresh via `/v1/auth/refresh`, then retries
- Throws `ApiError` with status code and message

### SSE Client (`src/lib/sse.ts`)

- `connectSSE(path, body, options)` -- POST-based SSE streaming
- Uses `fetch` + `ReadableStream` (not browser `EventSource` which only supports GET)
- Parses `event:`, `data:`, `id:` fields manually
- Returns `AbortController` for cancellation

### Auth Utilities (`src/lib/auth.ts`)

- Token storage in `localStorage` (`blackbox_access_token`, `blackbox_refresh_token`)
- `getAccessToken()`, `setTokens()`, `clearTokens()`, `isAuthenticated()`

## Key Dependencies & Configuration

**Dependencies** (`package.json`):
- `next 16.1.6`, `react 19.2.3`, `react-dom 19.2.3`
- `zustand 5.0.11` -- global state management
- `@dnd-kit/core 6.3.1`, `@dnd-kit/sortable 10.0.0` -- drag-and-drop for prompt blocks
- `@tanstack/react-virtual 3.13.18` -- virtualized lists
- `radix-ui 1.4.3` -- UI primitives (via shadcn/ui)
- `lucide-react` -- icons
- `class-variance-authority`, `clsx`, `tailwind-merge` -- styling utilities

**Dev Dependencies**:
- `tailwindcss 4`, `@tailwindcss/postcss`
- `typescript 5`, `eslint` + `eslint-config-next`
- `shadcn` -- component scaffolding CLI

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
| Chat Store | `src/stores/chat-store.ts` | conversations, messages, streaming state, SSE event handling |

The chat store (Zustand) handles:
- Conversation list loading & creation
- Message CRUD (send, regenerate, edit, delete)
- Branch switching
- Optimistic updates for sent messages
- SSE event dispatching (message_start, content_chunk, token_usage, error, done)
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

### UI Components

| Component | File | Description |
|-----------|------|-------------|
| **Chat** | | |
| `content-block.tsx` | `src/components/chat/` | Renders message content (text, stickers, media) |
| `message-item.tsx` | `src/components/chat/` | Single message row with actions |
| `message-list.tsx` | `src/components/chat/` | Scrollable message list |
| `branch-navigator.tsx` | `src/components/chat/` | Branch switching UI |
| **Characters** | | |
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
| **Prompts** | | |
| `prompt-canvas.tsx` | `src/components/` | Drag-and-drop prompt block editor |
| **shadcn/ui** | `src/components/ui/` | button, input, card, label, dialog, select, avatar, separator, textarea, scroll-area, sheet, switch, badge, tabs, popover |

## Data Model (Client-Side Types)

Main types defined in stores and hooks:

```typescript
// Chat Store
interface Conversation { id, character_id, title, status, created_at, updated_at }
interface Message { id, conversation_id, parent_id, regen_group_id, role, content, is_active, is_deleted, created_at }

// Characters Hook
interface Character { id, name, avatar_url, persona, is_default, embedding_model, embedding_dim, memory_recall_enabled, memory_write_enabled, ... }
```

## Test & Quality

- **Tests**: None. No test files, test directories, or test framework configured.
- **Linting**: ESLint with `eslint-config-next` (`npm run lint`)
- **Type checking**: TypeScript strict mode via tsconfig

## FAQ

- **Q: How does the frontend proxy API requests in development?**
  A: `next.config.ts` uses `rewrites()` to proxy `/api/*` to `http://localhost:8000/*`.

- **Q: How does SSE streaming work on the frontend?**
  A: `connectSSE()` sends a POST with `Accept: text/event-stream`, reads the response body with a `ReadableStream` reader, and manually parses SSE frames. The chat store's `handleSSEEvent` function dispatches events to update streaming state.

- **Q: How is authentication managed?**
  A: Tokens stored in localStorage. The `api()` wrapper auto-attaches Bearer token and transparently refreshes on 401. The home page redirects unauthenticated users to `/auth/login`.

## Related Files

```
frontend/
  src/
    app/                    # Next.js App Router pages
      auth/                 # Login + Register
      settings/             # Settings + Prompts
      layout.tsx            # Root layout
      page.tsx              # Home (auth guard)
      globals.css           # Global styles (Tailwind)
    components/
      ui/                   # shadcn/ui primitives (16 components)
      chat/                 # Chat UI components (5 files)
      *.tsx                 # Feature components (character, memory, media, sticker, prompt)
    hooks/                  # Custom data hooks (6 files)
    stores/                 # Zustand stores (chat-store.ts)
    lib/                    # Utilities (api, auth, sse, utils)
  public/                   # Static assets (SVG icons)
  package.json
  tsconfig.json
  next.config.ts
  Dockerfile
  .dockerignore
```

## Changelog

| Date | Action | Details |
|------|--------|---------|
| 2026-02-09 | Created | Initial scan and documentation |
