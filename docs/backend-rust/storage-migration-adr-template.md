# ADR template: Storage and artifact ownership migration

Status: draft template
Date: 2026-03-25
Owner: TBD
Related plan: `.omx/plans/ralplan-backend-rust-rewrite-deliberative-20260325.md`

## Context

Current Python/storage evidence:
- `docker-compose.yml:49-50` mounts `./storage` to `/app/backend/storage`
- backup/export/restore ownership currently lives in Python services and routers
- current deploy topology does not separate storage cleanup authority by runtime

## Decision to make

Define how uploads, exports, backups, and cleanup authority migrate from Python
ownership to Rust ownership without dual-write or dual-cleanup ambiguity.

## Required questions

### 1. Storage path compatibility contract
- relative path rules
- directory layout
- filename semantics
- checksum semantics
- metadata expectations

### 2. Coexistence rules during migration
- how Python-written artifacts are read by Rust
- how Rust-written artifacts are read by Python during rollback
- whether any format versioning marker is required

### 3. Cleanup authority handoff
- who owns cleanup before cutover
- exact switch condition for cleanup owner
- proof that old cleanup owner is disabled

### 4. Export/archive truth source
- who is the sole source of truth for list/download/restore visibility
- how job/result metadata maps to artifacts

### 5. Rollback handling
- how Python discovers artifacts created by Rust during rollback
- how ownership is re-established without duplicate cleanup

### 6. Backfill / migration scope
- whether old artifacts need migration
- if yes, how backfill is sequenced and rolled back

## Decision
- TBD

## Consequences
- TBD

## Required evidence before approval
- artifact inventory
- compatibility sample set
- cleanup handoff drill
- rollback drill with mixed old/new artifacts
