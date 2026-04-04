# Deploy unit restart drill — 2026-03-31

Status: recorded live deploy-split restart drill
Date: 2026-03-31
Operator: `codex`
Scope: deploy-unit restartability evidence only; **not** a broad route-owner,
storage/artifact, or Phase 5 approval

## Purpose

Record one live Gate B.5 drill that proves the current split runtime services
can be force-recreated one at a time with a `docker compose ... up -d --no-deps
--force-recreate <service>` action, while sibling runtime services and
dependency services keep their container ids.

This drill does **not** prove:

- broad public `/api` cutover
- storage/artifact ownership transfer
- Python retirement
- rollback across two different published image tags

## Grounding

- deploy split truth sources:
  - `docs/backend-rust/deploy-unit-inventory.md`
  - `docs/backend-rust/deploy-split-review.md`
- live drill script:
  - `scripts/run_backend_rust_deploy_unit_restart_drill.py` (nginx env rewrite
    keys include `AUTH_API_UPSTREAM` alongside other upstream switches; gateway
    restarts pick up auth routing with the same mechanism)
- raw artifact bundle:
  - `.omx/artifacts/backend-rust-deploy-unit-restart-drill-20260331T212620Z/`

## Environment blocker surfaced and resolved during the drill

The first live compose attempt revealed a real repo/runtime blocker:

- `.env.dev` is intentionally host-oriented (`localhost` / `127.0.0.1`) for
  local non-container dev
- that env file is **not** compose-safe for the full multi-service runtime,
  because containerized `blackbox-api` / Rust worker lanes cannot reach
  Postgres/Redis on `localhost`

The drill script now resolves this truthfully by:

1. reading the requested env file (`.env.dev` in this run)
2. writing a temporary compose-only effective env file under the artifact dir
   (`compose-effective.env`)
3. rewriting:
   - `DATABASE_URL` host → `postgres`
   - `REDIS_URL` host → `redis`
4. leaving the user’s local `.env.dev` untouched

This is evidence of a deploy-proofing requirement, not a claim that `.env.dev`
itself should stop being host-oriented.

## Command run

```bash
python3 scripts/run_backend_rust_deploy_unit_restart_drill.py \
  --env-file .env.dev \
  --timeout-seconds 600
```

## What the drill did

1. brought up the full split topology with the compose-safe effective env
2. captured an initial `docker compose ps --format json` snapshot
3. restarted each runtime service independently:
   - `blackbox-api`
   - `blackbox-worker`
   - `blackbox-scheduler`
   - `blackbox-frontend`
   - `blackbox-rust-api`
   - `blackbox-rust-memory-writeback-worker`
   - `blackbox-rust-memory-rebuild-worker`
   - `blackbox-gateway`
4. after each step, captured a fresh `docker compose ps --format json` snapshot
5. verified that:
   - only the targeted runtime service changed container id
   - sibling runtime services kept their container ids
   - `postgres` and `redis` kept their container ids
   - all services returned to healthy state before the next step

## Result summary

| Target service | Changed runtime container ids | Dependency container ids changed? | Snapshot |
| --- | --- | --- | --- |
| `blackbox-api` | `blackbox-api` only | no | `.omx/artifacts/backend-rust-deploy-unit-restart-drill-20260331T212620Z/step-01-blackbox-api-ps.json` |
| `blackbox-worker` | `blackbox-worker` only | no | `.omx/artifacts/backend-rust-deploy-unit-restart-drill-20260331T212620Z/step-02-blackbox-worker-ps.json` |
| `blackbox-scheduler` | `blackbox-scheduler` only | no | `.omx/artifacts/backend-rust-deploy-unit-restart-drill-20260331T212620Z/step-03-blackbox-scheduler-ps.json` |
| `blackbox-frontend` | `blackbox-frontend` only | no | `.omx/artifacts/backend-rust-deploy-unit-restart-drill-20260331T212620Z/step-04-blackbox-frontend-ps.json` |
| `blackbox-rust-api` | `blackbox-rust-api` only | no | `.omx/artifacts/backend-rust-deploy-unit-restart-drill-20260331T212620Z/step-05-blackbox-rust-api-ps.json` |
| `blackbox-rust-memory-writeback-worker` | `blackbox-rust-memory-writeback-worker` only | no | `.omx/artifacts/backend-rust-deploy-unit-restart-drill-20260331T212620Z/step-06-blackbox-rust-memory-writeback-worker-ps.json` |
| `blackbox-rust-memory-rebuild-worker` | `blackbox-rust-memory-rebuild-worker` only | no | `.omx/artifacts/backend-rust-deploy-unit-restart-drill-20260331T212620Z/step-07-blackbox-rust-memory-rebuild-worker-ps.json` |
| `blackbox-gateway` | `blackbox-gateway` only | no | `.omx/artifacts/backend-rust-deploy-unit-restart-drill-20260331T212620Z/step-08-blackbox-gateway-ps.json` |

The aggregate summary is stored at:

- `.omx/artifacts/backend-rust-deploy-unit-restart-drill-20260331T212620Z/summary.json`
- `.omx/artifacts/backend-rust-deploy-unit-restart-drill-20260331T212620Z/auth-hybrid-truth-audit/summary.json`

## Follow-up image-tag rollback path

The drill script now also supports a **published-image rollback rehearsal**
without changing its original baseline semantics:

```bash
python3 scripts/run_backend_rust_deploy_unit_restart_drill.py \
  --env-file .env.dev \
  --baseline-service-image blackbox-api=chouann/blackbox-api:<baseline-tag> \
  --baseline-service-image blackbox-rust-api=chouann/blackbox-rust-api:<baseline-tag> \
  --baseline-service-image blackbox-gateway=chouann/blackbox-gateway:<baseline-tag> \
  --runtime-services blackbox-api,blackbox-rust-api,blackbox-gateway \
  --rollback-service-image blackbox-api=chouann/blackbox-api:<rollback-tag> \
  --rollback-service-image blackbox-rust-api=chouann/blackbox-rust-api:<rollback-tag> \
  --rollback-service-image blackbox-gateway=chouann/blackbox-gateway:<rollback-tag> \
  --timeout-seconds 600
```

For a **published-tag** rehearsal, the same drill can now derive the per-unit
image refs from git tags directly and force a readiness preflight first:

```bash
python3 scripts/run_backend_rust_deploy_unit_restart_drill.py \
  --env-file .env.dev \
  --runtime-services blackbox-api,blackbox-rust-api,blackbox-gateway \
  --baseline-tag v0.2.7 \
  --rollback-tag v0.2.8 \
  --timeout-seconds 600
```

What this adds:

1. the drill can now separate **baseline image selection** from **rollback-step
   image selection**, so evidence can show an actual image swap instead of
   restarting the same tag twice
2. the compose-effective env now splits into baseline and rollback env files,
   both derived from the same source env file without mutating it
3. each override is now preflight-checked: the drill requires either a local
   image id (`docker image inspect`) or a resolvable remote manifest
   (`docker manifest inspect`) before it starts
4. the drill summary now records `before_image` / `after_image`,
   `before_image_id` / `after_image_id`, and whether the restarted service
   actually switched image digest
5. `summary.json.stop_line.image_tag_rollback_proof` turns `true` only when the
   drill was run with explicit per-service image overrides **and** every
   overridden runtime service actually changed image digest during the restart
6. before any restart steps run, the drill now also executes
   `scripts/audit_backend_rust_auth_hybrid_truth.py` and stores the resulting
   readiness artifact under `auth-hybrid-truth-audit/` inside the main drill
   artifact bundle; the main drill `summary.json` also records
   `auth_hybrid_truth_preflight_artifact_dir` plus
   `auth_hybrid_truth_preflight_summary`, and keeps
   `summary.json.stop_line.auth_hybrid_truth_audit_ready` truthful, so deploy
   restart evidence cannot silently proceed once the narrow auth route-family
   boundary drifts
7. when `--baseline-tag` / `--rollback-tag` are used, the drill first runs
   `scripts/audit_backend_rust_published_release_images.py` and stores the
   resulting readiness artifact under `published-release-audit/` inside the
   main drill artifact bundle; the main drill `summary.json` also records
   `published_tag_preflight_artifact_dir` plus
   `published_tag_preflight_summary`, so a published-tag attempt fails with
   exact release-proof blockers instead of silently skipping missing
   prerequisites

Stop line:

- this script support does **not** mean the repo now has recorded proof for
  image-tag rollback across distinct published versions
- that proof still requires an executed artifact bundle using real older
  published tags for the selected runtime units and an operator write-up that
  records the exact tags/digests exercised

## 2026-04-01 follow-up: recorded local distinct-image rollback proof

Status: recorded local distinct-image rollback rehearsal for selected runtime
services

On 2026-04-01, the same drill path was executed against a **local baseline vs
current image pair** for the three services that matter most to the auth hybrid
route-family:

- `blackbox-api`
- `blackbox-rust-api`
- `blackbox-gateway`

Artifact bundle:

- `.omx/artifacts/backend-rust-deploy-unit-restart-drill-20260401T155925Z-auth-image-swap-v2/`

Why this matters:

1. it proves the Gate B.5 script does more than restart the same image twice
2. it records a real `before_image` / `after_image` and image-id change for all
   explicitly overridden runtime services
3. it drives `summary.json.stop_line.image_tag_rollback_proof` to `true` for
   this local artifact bundle

What was exercised:

- baseline image tags:
  - `chouann/blackbox-api:gate-b5-base-b2698aa`
  - `chouann/blackbox-rust-api:gate-b5-base-b2698aa`
  - `chouann/blackbox-gateway:gate-b5-base-b2698aa`
- rollback-step image tags:
  - `chouann/blackbox-api:gate-b5-head-8bd1e56`
  - `chouann/blackbox-rust-api:gate-b5-head-8bd1e56`
  - `chouann/blackbox-gateway:gate-b5-head-8bd1e56`

The summary records:

- `changed_image_services = ["blackbox-api", "blackbox-gateway", "blackbox-rust-api"]`
- `stop_line.image_tag_rollback_proof = true`
- per-step image-id movement for all three selected services

Operator note:

- this run also used a dedicated `COMPOSE_PROJECT_NAME` plus a non-default
  `FRONTEND_PORT` so the proof did not trample the earlier `blackbox-rust-drill`
  compose project

Important boundary:

- this is **real local distinct-image rollback evidence**
- it is **not yet** proof across two already-published release tags
- it still depends on the auth hybrid truth audit staying green, which only
  proves the narrow `/api/v1/auth/*` route-family boundary and Python rollback
  target remain intact
- it does **not** upgrade the repo to broad public `/api` cutover, storage
  ownership transfer, or Python retirement

## 2026-04-01 follow-up: published release image audit

Status: recorded Gate B.5 preflight audit for published-tag rollback readiness

The repo now also carries a dedicated audit for the next stronger Gate B.5
question:

- `docs/backend-rust/published-release-image-audit-20260401.md`
- `.omx/artifacts/backend-rust-published-release-image-audit-20260401T170100Z/`

What that audit proves:

1. recent release tags (`v0.2.7`, `v0.2.8`) exist locally and as GitHub
   releases
2. the `Release & Publish Docker` workflow completed successfully for those
   tags
3. those historical tags were still published by the older monolith workflow
   shape, so they produced `chouann/blackbox:<tag>` rather than split-runtime
   auth-lane images like `chouann/blackbox-api:<tag>`,
   `chouann/blackbox-rust-api:<tag>`, and
   `chouann/blackbox-gateway:<tag>`
4. the historical monolith image manifests are inspectable, but the audited
   tags are still incompatible with the current split-runtime rollback path
5. the local released tag set still stops before the split-runtime publication
   workflow era, so there is not yet a truthful published-tag baseline /
   rollback pair for the current auth-lane split-runtime drill

Why this matters:

- it turns the remaining published-tag rollback blocker into a concrete
  preflight failure instead of a vague TODO
- it shows the missing step is not git/release metadata; it is that the
  audited release set predates split-runtime publication for the required auth
  lane services

Boundary:

- this audit is **not** a published-tag rollback drill
- it is a release-proof readiness check explaining why the published-tag drill
  still cannot be claimed yet

## Truthful conclusion

Gate B.5 now has repo-backed live evidence for **service-scoped runtime-unit
restartability** across the current split topology.

That is stronger than the earlier state of “split runtime roles exist on paper”
because the repo now proves each runtime unit can be force-recreated without
dragging sibling runtime services or dependency services through the same
restart.

## Remaining stop lines after this drill

Even after this drill:

- the public `/api` ingress owner is still Python
- rollback evidence for broad public route families is still missing
- storage/artifact ownership is still Python-owned
- job semantics / storage / route-owner approvals are still open
- image-tag rollback across two distinct published versions is still unproven
