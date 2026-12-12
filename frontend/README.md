# BlackBox Admin Console (`frontend/`)

Next.js 16 / React 19 **Administrator Console** for BlackBox (`/admin/*` and
`/auth/login`). All end-user workflows live in the native iOS app under `ios/`;
non-admin accounts cannot sign into the web console.

## Local development

Start the Rust production backend stack from the repository root:

```bash
make dev
```

`make dev` starts PostgreSQL, Redis, and Hindsight (`docker-compose.dev.yml`),
applies SQLx migrations (`rust/crates/migrate/migrations`), and launches the
Rust API, Rust workers, and Rust schedulers.

Then start the Admin Console in a second terminal (listens on
`http://localhost:3000`):

```bash
cd frontend
npm install
npm run dev
```

API requests use the Next.js rewrite in `next.config.ts`:

- frontend path: `/api/:path*`
- default upstream: `http://127.0.0.1:8080/api/:path*` (the Rust API under `rust/`)
- override upstream with `BACKEND_ORIGIN`, for example:

```bash
BACKEND_ORIGIN=http://127.0.0.1:8080 npm run dev
```

`rust/` is the sole production backend; the legacy `backend/` directory is not
a production runtime and is not part of the frontend dev path.

## Useful commands

```bash
npm run lint
npx next typegen && npx tsc --noEmit
npm test
npm run build
```

Shared UI and product direction lives in the repo-root `AGENTS.md`, `DESIGN.md`,
and `PRODUCT.md`, anchored in `src/app/globals.css`, `src/app/layout.tsx`,
`src/app/admin/layout.tsx`, and
`src/components/admin/model-providers-workspace.tsx`.
