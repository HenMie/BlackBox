# Published release image audit — 2026-04-01

Status: recorded Gate B.5 published release rollback proof audit
Date: 2026-04-01
Operator: `codex`
Scope: audit only; **not** a published-tag rollback rehearsal

## Purpose

Record an executable audit that answers a narrower Gate B.5 question truthfully:

- do the recent GitHub release tags exist?
- did the `Release & Publish Docker` workflow succeed for those tags?
- were those historical tags published by a workflow shape compatible with the
  current auth-lane split-runtime rollback target?
- do the image manifests exist for the image refs that those historical
  workflows actually published?

This audit exists to turn the Gate B.5 published release stop line into
concrete evidence instead of vague wording.

Important wording boundary:

- this audit is no longer only a simple operator-environment visibility check
- it correlates workflow source, historical release-run behavior, and manifest
  inspection so the blocker is described as a release-shape truth, not just a
  transient preflight symptom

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
4. historical release workflow publication shape for each audited tag
5. `docker manifest inspect` availability for the image refs those workflows
   actually published

Current default audit set:

- release tags: `v0.2.9`, `v0.2.11`
- services/images:
  - `blackbox-api` → `chouann/blackbox-api`
  - `blackbox-rust-api` → `chouann/blackbox-rust-api`
  - `blackbox-gateway` → `chouann/blackbox-gateway`

## Command run

```bash
python3 scripts/audit_backend_rust_published_release_images.py \
  --release-tag v0.2.9 \
  --release-tag v0.2.11 \
  --artifacts-dir .omx/artifacts/backend-rust-published-release-image-audit-20260411T071200Z
```

## Artifact bundle

- `.omx/artifacts/backend-rust-published-release-image-audit-20260411T071200Z/`
- summary:
  - `.omx/artifacts/backend-rust-published-release-image-audit-20260411T071200Z/summary.json`
- command log:
  - `.omx/artifacts/backend-rust-published-release-image-audit-20260411T071200Z/commands.log`

## Result summary

### Release/tag evidence

For both audited tags:

- local git tag exists
- GitHub Release exists
- `Release & Publish Docker` workflow exists and completed with `success`

Audited tags:

- `v0.2.9`
- `v0.2.11`

### Publication-shape evidence

For both audited tags:

- `git show <tag>:.github/workflows/release.yml` shows the split-runtime
  publication shape:
  - `images: ${{ env.IMAGE }}-${{ matrix.image_suffix }}`
  - per-runtime publication matrix
  - per-runtime image suffixes for API / gateway / Rust API
- the corresponding release runs published split-runtime auth-lane image refs:
  - `chouann/blackbox-api:0.2.9`
  - `chouann/blackbox-rust-api:0.2.9`
  - `chouann/blackbox-gateway:0.2.9`
  - `chouann/blackbox-api:0.2.11`
  - `chouann/blackbox-rust-api:0.2.11`
  - `chouann/blackbox-gateway:0.2.11`

### Published image-manifest evidence

For the per-unit image targets that those audited tags published:

- `chouann/blackbox-api:0.2.9` → manifest inspectable
- `chouann/blackbox-rust-api:0.2.9` → manifest inspectable
- `chouann/blackbox-gateway:0.2.9` → manifest inspectable
- `chouann/blackbox-api:0.2.11` → manifest inspectable
- `chouann/blackbox-rust-api:0.2.11` → manifest inspectable
- `chouann/blackbox-gateway:0.2.11` → manifest inspectable

So the blocker is **not** “release metadata is missing”, and for this audited
set it is no longer a release-shape incompatibility.

The audit summary therefore records:

- `stop_line.published_release_evidence_present = true`
- `stop_line.published_image_manifests_present = true`
- `stop_line.requested_runtime_publication_compatible = true`
- `stop_line.compatible_local_release_tags_present = true`
- `stop_line.audited_distinct_release_versions_present = true`
- `stop_line.published_tag_rollback_ready = true`
- published release tags and per-unit Docker manifests are both present for
  the audited set

## Why this matters

This closes an ambiguity in the previous Gate B.5 wording:

- before this audit, the repo already had truthful wording that
  **published-tag rollback remained unproven**
- after this audit, the repo now also has executable evidence showing the
  release/tag side is ready for a truthful published rollback pair:
  GitHub release/tag evidence exists, the split-runtime workflow shape applies
  to the audited tags, and the per-unit manifests are inspectable for the
  auth-lane trio.

## Stop line after this audit

This audit still falls short of a real published-tag rollback rehearsal because:

1. it does not run `docker compose` against two released image versions
2. it does not capture `before_image` / `after_image` movement for published
   tags in a live compose runtime
3. it proves the published release pair is ready for drill use, not that the
   live rollback has already been exercised

## Truthful conclusion

Gate B.5 now has:

- repo-backed split-runtime topology evidence
- repo-backed service-scoped restart evidence
- repo-backed **local distinct-image** rollback evidence for the auth lane
- repo-backed **published release image audit** evidence proving the release
  pair is ready for a truthful auth-lane published rollback drill
- a truthful split-runtime published baseline/rollback pair:
  `v0.2.9` → `v0.2.11`

Gate B.5 still does **not** have:

- broad public `/api` cutover proof
- storage/artifact ownership handoff proof
- Python retirement proof
