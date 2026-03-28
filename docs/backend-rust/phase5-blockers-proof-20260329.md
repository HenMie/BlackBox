# Phase 5 blocker proof — 2026-03-29

Date: 2026-03-29
Worker: worker-3
Scope: prove the truthful remaining blocker set for Phase 5 Python decommission
on `spike/backend-rust-planning` without overclaiming new readiness.

## Verdict

Phase 5 Python retirement is still blocked.

The repo already proves the narrow candidate-write scaffold is implemented and
operator-exercisable, so the remaining blocker set is **not** "missing narrow switch/runtime scaffolding". The remaining blockers are now the broader control
plane and approval gates required before Python can stop owning production
traffic and runtime duties.

## Repo evidence that the narrow slice is already real

### Narrow switch surface exists today

- `nginx.conf:4-9` defines env-scoped upstream knobs for the gateway:
  `DEFAULT_API_UPSTREAM`, `CHAT_API_UPSTREAM`, `TOKEN_USAGE_API_UPSTREAM`,
  `MEMORY_WRITEBACK_API_UPSTREAM`, and `RUST_API_UPSTREAM`.
- `nginx.conf:32-198` routes the approved narrow candidate-write internals
  (`message-start`, `chat-finalize`, `message-content`, `token-usage`,
  `memory-writeback*`, and `text-generate`) through those scoped upstreams.
- `nginx.conf:200-212` still keeps the public `/api/` surface on
  `DEFAULT_API_UPSTREAM`, i.e. Python by default.

### Split runtime roles already exist

- `docker-entrypoint.sh:29-57` renders gateway upstream config from the same
  scoped envs used by the gateway proof above.
- `docker-entrypoint.sh:59-100` exposes dedicated launch paths for
  `api`, `worker`, `scheduler`, `frontend`, `gateway`, `rust-api`, and
  `rust-memory-writeback-worker`.
- `docker-compose.yml:38-244` defines separate runtime services and
  healthchecks for `blackbox-api`, `blackbox-worker`, `blackbox-scheduler`,
  `blackbox-frontend`, `blackbox-gateway`, `blackbox-rust-api`, and
  `blackbox-rust-memory-writeback-worker`.

### The current owner snapshot is still narrow by design

- `docs/backend-rust/route-owner-manifest-v0.md:14-21` keeps the default owner
  chain on Python until a domain is explicitly approved.
- `docs/backend-rust/route-owner-manifest-v0.md:68-72` records that only the
  narrow chat write-producing internals, token-usage ledger write, and memory
  writeback primitives are implemented as Rust `candidate_write` slices.
- `docs/backend-rust/route-owner-approval-packet-20260328.md:71-77` states the
  current packet does **not** prove broad public `/api` cutover, public SSE /
  token-read ownership transfer, storage/artifact handoff, or Python retirement.

## Exact blockers that still prevent Phase 5

### 1. Public route ownership has not moved off Python

This is the clearest technical blocker.

- `nginx.conf:200-212` still sends the public `/api/` surface to
  `DEFAULT_API_UPSTREAM`.
- `docs/backend-rust/deploy-split-review.md:198-200` explicitly says the
  route-owner switch artifact is still narrow and that public `/api/` traffic
  remains Python-owned.
- `docs/backend-rust/route-owner-manifest-v0.md:39-49` still lists every public
  domain row with Python as traffic owner, DB write owner, storage owner, and
  rollback target.

**Why this blocks Phase 5:** Python cannot be retired while the public API
surface still lands on Python-owned routes.

### 2. Runtime ADR / runbook approvals are still open

This is the clearest governance blocker.

- `docs/backend-rust/deploy-split-review.md:130-135` shows Gate C still open:
  job semantics ADR approved = no, storage migration ADR approved = no,
  route-owner / rollback-owner runbook approved = no.
- `docs/backend-rust/route-owner-approval-packet-20260328.md:50-55` repeats the
  same open sign-off boxes.

**Why this blocks Phase 5:** the repo has approval-ready drafts, but not an
approved owner-handoff decision set.

### 3. Shadow review approval is still open

- `docs/backend-rust/deploy-split-review.md:222-224` says the first live
  shadow sample-set packet exists but the approver review box remains open.
- `docs/backend-rust/shadow-mirror-policy.md:163-170` keeps
  `first live shadow sample set reviewed by approver` unchecked.

**Why this blocks Phase 5:** reviewer evidence exists, but the policy gate is
still not signed off.

### 4. Broad rollback proof does not exist yet

- `docs/backend-rust/deploy-split-review.md:206-209` says there is still no
  recorded rollback drill proving broad Rust/public traffic can be removed from
  traffic without image rebuild.
- `docs/backend-rust/deploy-split-review.md:161-163` and `189-191` keep the
  narrow chat/token drills explicitly below public-route / Phase 5 proof.

**Why this blocks Phase 5:** today’s rollback evidence only covers the narrow
candidate-write lanes, not broader public ownership transfer.

## Blocked truth in one sentence

Phase 5 is blocked because Python still owns the public `/api/` surface and the
owner-handoff approvals/review for broader cutover are still open; it is **not**
blocked by a missing narrow candidate-write scaffold.
