# BlackBox Frontend

Next.js 16 / React 19 frontend for BlackBox. The frontend is normally started
from the repository root with the Rust backend stack:

```bash
make dev
```

`make dev` starts PostgreSQL, Redis, Alembic migrations, the Rust API, Rust
workers, and this frontend. The frontend listens on `http://localhost:3000`.

## Local frontend-only development

```bash
cd frontend
npm install
npm run dev
```

API requests use the Next.js rewrite in `next.config.ts`:

- frontend path: `/api/:path*`
- default upstream: `http://127.0.0.1:8080/api/:path*`
- override upstream with `BACKEND_ORIGIN`, for example:

```bash
BACKEND_ORIGIN=http://127.0.0.1:8080 npm run dev
```

The default upstream is the Rust API. Python FastAPI is only a rollback/
compatibility surface and is not part of the normal frontend dev path.

## Useful commands

```bash
npm run lint
npm test
npm run build
```

Shared UI and product direction lives in the repo-root guidance files and in
`src/app/globals.css`, `src/app/layout.tsx`, `src/components/app-layout.tsx`,
`src/components/settings/settings-workspace.tsx`, and `src/app/social/page.tsx`.
