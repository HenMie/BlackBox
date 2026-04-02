# Published release image audit — 2026-04-01

Status: recorded Gate B.5 release-proof blocker audit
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

This audit exists to turn the remaining Gate B.5 stop line into concrete
evidence instead of vague wording.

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

### Historical publication-shape evidence

For both audited tags:

- `git show <tag>:.github/workflows/release.yml` shows the older monolith
  publication shape:
  - `images: ${{ env.IMAGE }}`
  - no runtime publication matrix
  - no per-runtime image suffixes
- the corresponding historical release runs pushed only:
  - `chouann/blackbox:0.2.7`
  - `chouann/blackbox:0.2.8`
- they did **not** publish split-runtime auth-lane image refs such as:
  - `chouann/blackbox-api:<tag>`
  - `chouann/blackbox-rust-api:<tag>`
  - `chouann/blackbox-gateway:<tag>`
- concretely, the current auth-lane rollback path would need refs such as:
  - `chouann/blackbox-api:0.2.7`
  - `chouann/blackbox-rust-api:0.2.7`
  - `chouann/blackbox-gateway:0.2.7`
  - `chouann/blackbox-api:0.2.8`
  - `chouann/blackbox-rust-api:0.2.8`
  - `chouann/blackbox-gateway:0.2.8`

### Published image-manifest evidence

For the historical image target that those audited tags actually published:

- `chouann/blackbox:0.2.7` → manifest inspectable
- `chouann/blackbox:0.2.8` → manifest inspectable

So the blocker is **not** “release metadata is missing” and is no longer best
described as “nothing was inspectable”.

The blocker is now tighter:

- the audited tags were published by a historical **monolith-only** workflow
- those tags therefore predate split-runtime publication for the current
  auth-lane rollback services
- they are not valid published-tag rollback candidates for the current
  `blackbox-api` / `blackbox-rust-api` / `blackbox-gateway` drill path

The audit summary therefore records:

- `stop_line.published_release_evidence_present = true`
- `stop_line.published_image_manifests_present = true`
- `stop_line.requested_runtime_publication_compatible = false`
- `stop_line.compatible_local_release_tags_present = false`
- `stop_line.published_tag_rollback_ready = false`
- published-tag rollback remains unproven for the audited release set

## Why this matters

This closes an ambiguity in the previous Gate B.5 wording:

- before this audit, the repo already had truthful wording that
  **published-tag rollback remained unproven**
- after this audit, the repo now also has executable evidence showing
  **why** it remains unproven for the audited release tags:
  GitHub release/tag evidence exists, and the historical monolith image
  manifests are inspectable, but the audited tags predate split-runtime
  publication for the auth-lane services used by the current rollback path

That means the remaining blocker is no longer “maybe nobody checked”; it is a
concrete release-shape incompatibility for the current audited set.

There is one more operator-meaningful implication:

- the current local tag set stops at `v0.2.8`
- the split-runtime release workflow landed later on `main`
- the repo still needs **two released tags from the split-runtime publication
  workflow era** before a truthful published-tag baseline/rollback pair exists
- so the repo does not yet have **two released tags from the split-runtime
  publication era** to use as a truthful published-tag baseline/rollback pair

## Stop line after this audit

This audit still falls short of a real published-tag rollback rehearsal because:

1. it does not run `docker compose` against two released image versions
2. it does not capture `before_image` / `after_image` movement for published
   tags in a live compose runtime
3. it proves the audited historical tags are monolith-only and therefore do
   not satisfy the split-runtime precondition for the current rollback path,
   not that rollback has been exercised

## Truthful conclusion

Gate B.5 now has:

- repo-backed split-runtime topology evidence
- repo-backed service-scoped restart evidence
- repo-backed **local distinct-image** rollback evidence for the auth lane
- repo-backed **published release image audit** evidence explaining why
  published-tag rollback is still not ready

Gate B.5 still does **not** have:

- an executed artifact bundle proving rollback across two distinct published
  release versions that actually published the split-runtime auth-lane images
- even before that drill, the repo still needs at least two released tags from
  the split-runtime publication workflow era
