# Repository Guidelines

## Project Structure & Module Organization

`frontend/` contains the Next.js 16 app: routes in `src/app`, shared
components in `src/components`, and helpers in `src/lib`, `src/hooks`, and
`src/stores`. Frontend tests live in `frontend/tests`. `backend/` contains the
FastAPI service: routers in `app/routers`, business logic in `app/services`,
schemas/models in `app/schemas` and `app/models`, and migrations in
`backend/alembic/versions`. Backend tests live in `backend/tests`. Browser
flows live in `e2e/tests`, with page objects in `e2e/pages` and fixtures in
`e2e/fixtures`. Use `scripts/` and `Makefile` for shared workflows.

## Build, Test, and Development Commands

- `make dev-setup` — create `backend/.venv`, install dependencies, and seed env
  files.
- `make dev` — start Docker infra, run migrations, and launch backend,
  frontend, TaskIQ worker, and scheduler.
- `make dev-migrate` — apply Alembic migrations against the dev database.
- `make test` — run backend and frontend unit suites.
- `make test-backend` / `make test-frontend` / `make test-e2e` — run a single
  test layer.
- `cd frontend && npm run lint` — run the frontend ESLint checks.

## Coding Style & Naming Conventions

Follow the existing style instead of reformatting unrelated files. TypeScript
uses 2-space indentation, `camelCase` for functions/hooks, and `PascalCase` for
React components. Python uses 4-space indentation and `snake_case` module
names. Prefer the `@/` alias for frontend imports from `src/*`. Frontend
linting is defined in `frontend/eslint.config.mjs`; no repo-wide formatter is
configured.

## Frontend Design Direction

For UI, UX, copy framing, or visual-system work, align with the latest local
design context in the repo-root `CLAUDE.md` (local artifact, gitignored) and
the current frontend truth sources in `frontend/src/app/globals.css`,
`frontend/src/app/layout.tsx`, `frontend/src/components/app-layout.tsx`,
`frontend/src/components/settings/settings-workspace.tsx`, and
`frontend/src/app/social/page.tsx`.

Current design direction:

- product framing: **relationship-first chat / social product** before generic AI dashboard
- brand tone: **淡雅、温暖、可信**
- visual direction: **优雅、轻盈、精致的聊天 / 社媒 app 风格**
- prefer polished consumer chat patterns, refined hierarchy, soft warmth,
  restrained motion, and clear interaction rhythm over archive / paper metaphors
- avoid generic AI dashboard chrome, flashy glassmorphism, neon futurism, and
  decorative theme styling that overwhelms the communication experience
- keep chat, social, and settings in one shared shell but with distinct moods
- trust must stay visible: status, memory state, profile context, recovery
  paths, and errors should be explicit
- accessibility remains a hard requirement: target WCAG AA, respect reduced
  motion, and never rely on color alone for critical state

## Testing Guidelines

Backend tests use `pytest` with coverage for `backend/app`; place files in
`backend/tests` as `test_*.py`. Frontend tests use Vitest + Testing Library in
`frontend/tests` as `*.test.ts` or `*.test.tsx`. E2E uses Playwright with
`*.spec.ts` files in `e2e/tests`. No numeric coverage threshold is configured,
so add or update tests for every changed behavior and keep `make test` green.

When changing LLM provider routing, prompt token estimation, or provider
validation, also run the focused verification chain:

- `cd backend && .venv/bin/pip install --dry-run -r requirements.txt`
- targeted backend suites under `tests/llm/`, `tests/unit/services/`, and
  `tests/api/` for the touched provider/token paths
- `cd frontend && npm test -- --run tests/components/prompts/prompt-preview.test.tsx`
- `cd frontend && npm run lint -- src/components/prompts/prompt-preview.tsx src/components/chat/prompt-inspector.tsx src/stores/chat-store.ts tests/components/prompts/prompt-preview.test.tsx`

For token-related UI or backend work, reuse the shared truth-source helpers
instead of introducing parallel estimators:

- backend counting entrypoints: `PromptTokenCountService`,
  `summarize_text_metrics`, `summarize_single_text_metric`
- prompt preview should use template `model_preset_id` context when available
- prompt inspector should surface provider/model/base_url plus token estimate
  metadata when available
- token UIs should express semantics via labels or surrounding copy; do not prefix the numeric value itself with `~`, whether it is estimated or actual usage

## Commit & Pull Request Guidelines

Recent history follows Conventional Commits with scopes, for example
`feat(ui): ...`, `fix(table-fill): ...`, and `chore(release): ...`. Use the
same format with an imperative subject. Pull requests should target `main`,
summarize the change, link the related issue when applicable, and note any
migration or env-file impact. Include screenshots for UI changes because CI
validates backend tests, frontend tests, and Docker builds on every PR.

## Security & Configuration Tips

Create local env files from `.env.example` and `.env.dev.example`; never commit
real secrets. Keep `SECRET_KEY`, `POSTGRES_PASSWORD`, and `ENCRYPTION_KEY`
local-only, and use the Make targets so `backend/.env` stays synced with
`.env.dev`.

For provider credential validation, keep custom `base_url` probing on the
public HTTPS lane only: reject localhost/private-network targets, reject
embedded credentials, and do not widen success semantics beyond the explicit
HTTP codes the service is designed to trust.
