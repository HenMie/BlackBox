# Published release image audit — 2026-04-01

Status: recorded Gate B.5 release-proof blocker audit
Date: 2026-04-01
Operator: `codex`
Scope: audit only; **not** a published-tag rollback rehearsal

## Purpose

Record an executable audit that answers a narrower Gate B.5 question truthfully:

- do the recent GitHub release tags exist?
- did the `Release & Publish Docker` workflow succeed for those tags?
- do the required per-unit published Docker image manifests exist for the
  auth-lane services needed by the current rollback rehearsal path?

This audit exists to turn the remaining Gate B.5 stop line into concrete
evidence instead of vague wording.

Important wording boundary:

- this audit can only prove whether the required image manifests were
  **currently inspectable from the operator environment used for this run**
- it therefore records a preflight visibility result, not a universal
  registry-existence claim beyond that environment

This audit does **not** prove:

- a published-tag rollback drill across two distinct released versions
- broad public `/api` cutover readiness
- storage/artifact ownership transfer
- Python retirement

## Script

- `scripts/audit_backend_rust_published_release_images.py`

The script audits:

1. local git tag presence
2. GitHub Release presence
3. `Release & Publish Docker` workflow success for the same tag
4. `docker manifest inspect` availability for the required published per-unit
   runtime images

Current default audit set:

- release tags: `v0.2.7`, `v0.2.8`
- services/images:
  - `blackbox-api` → `chouann/blackbox-api`
  - `blackbox-rust-api` → `chouann/blackbox-rust-api`
  - `blackbox-gateway` → `chouann/blackbox-gateway`

## Command run

```bash
python3 scripts/audit_backend_rust_published_release_images.py \
  --release-tag v0.2.7 \
  --release-tag v0.2.8 \
  --artifacts-dir .omx/artifacts/backend-rust-published-release-image-audit-20260401T170100Z
```

## Artifact bundle

- `.omx/artifacts/backend-rust-published-release-image-audit-20260401T170100Z/`
- summary:
  - `.omx/artifacts/backend-rust-published-release-image-audit-20260401T170100Z/summary.json`
- command log:
  - `.omx/artifacts/backend-rust-published-release-image-audit-20260401T170100Z/commands.log`

## Result summary

### Release/tag evidence

For both audited tags:

- local git tag exists
- GitHub Release exists
- `Release & Publish Docker` workflow exists and completed with `success`

Audited tags:

- `v0.2.7`
- `v0.2.8`

### Published image-manifest evidence

For the required auth-lane runtime units, `docker manifest inspect` was not
currently able to inspect:

- `chouann/blackbox-api:0.2.7` → missing manifest
- `chouann/blackbox-rust-api:0.2.7` → missing manifest
- `chouann/blackbox-gateway:0.2.7` → missing manifest
- `chouann/blackbox-api:0.2.8` → missing manifest
- `chouann/blackbox-rust-api:0.2.8` → missing manifest
- `chouann/blackbox-gateway:0.2.8` → missing manifest

The audit summary therefore records:

- `stop_line.published_release_evidence_present = true`
- `stop_line.published_image_manifests_present = false`
- `stop_line.published_tag_rollback_ready = false`
- published-tag rollback remains unproven for the audited release set

## Why this matters

This closes an ambiguity in the previous Gate B.5 wording:

- before this audit, the repo already had truthful wording that
  **published-tag rollback remained unproven**
- after this audit, the repo now also has executable evidence showing
  **why** it remains unproven for the audited release tags in the current
  operator environment:
  GitHub release/tag evidence exists, but the required per-unit published image
  manifests are not currently inspectable

That means the remaining blocker is no longer “maybe nobody checked”; it is a
concrete release-artifact gap for the current audited set.

## Stop line after this audit

This audit still falls short of a real published-tag rollback rehearsal because:

1. it does not run `docker compose` against two released image versions
2. it does not capture `before_image` / `after_image` movement for published
   tags in a live compose runtime
3. it proves the release/image precondition is currently missing for the
   audited set, not that rollback has been exercised

## Truthful conclusion

Gate B.5 now has:

- repo-backed split-runtime topology evidence
- repo-backed service-scoped restart evidence
- repo-backed **local distinct-image** rollback evidence for the auth lane
- repo-backed **published release image audit** evidence explaining why
  published-tag rollback is still not ready

Gate B.5 still does **not** have:

- an executed artifact bundle proving rollback across two distinct published
  release versions
