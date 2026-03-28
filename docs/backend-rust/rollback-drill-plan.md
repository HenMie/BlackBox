# Rollback drill plan for backend-rust Phase 3 prerequisites

Status: approval-ready draft
Date: 2026-03-26
Owner: worker-2
Related execution addendum:
`docs/backend-rust/phase3-prereq-execution-plan.md`
Related control-plane runbook:
`docs/backend-rust/control-plane-rollback-runbook.md`
Related shadow policy:
`docs/backend-rust/shadow-mirror-policy.md`
Generated dry-run bundle template:
`docs/backend-rust/rollback-drill-dry-run-template.md`
Renderer:
`scripts/render_backend_rust_rollback_drill_bundle.py`

## Purpose

Define one dry-run rollback drill that can be executed before any Rust
production-write ownership transfer. The drill proves that control-plane
switches, old-emitter ownership, and post-rollback evidence can be exercised
without rebuilding the whole app image.

## Preconditions

The drill may run only if all statements below are true:

- deploy split artifacts exist for the candidate domain
- the route-owner manifest names a single production owner and a rollback target
- the candidate domain is narrower than "chat router as a whole"
- the Rust lane can be forced into `shadow` or `disabled` without image rebuild
- operator commands, health checks, and evidence output locations are known

## Drill target

Use a **single narrow candidate domain** only:

- preferred first drill target: chat message stream write path or token-usage
  ledger write path after route ownership has been explicitly split
- excluded from this drill: backup/export/restore, uploads/media, full cron
  runtime, admin cleanup, broad chat router cutover

## Roles

- route owner: flips traffic between Python and Rust for the chosen domain
- write owner: verifies only one runtime can mutate DB/job state
- rollback owner: executes rollback trigger and evidence capture
- observer: records timestamps, commands, and verdicts

A single person may hold multiple roles in a dry-run, but each role must still
be named in the artifact bundle.

## Rollback trigger conditions

Any one condition below is sufficient to trigger rollback during the drill:

1. parity mismatch exceeds the pre-agreed threshold for the chosen domain
2. health check for the Rust lane fails after ownership flip
3. evidence shows Python and Rust can both emit the same production job domain
4. storage/artifact cleanup ownership becomes ambiguous
5. operator cannot prove the active write owner within one observation window

## Dry-run procedure

### Phase A — Baseline capture before flip

Record:

- current route-owner manifest revision
- current traffic mode for the candidate domain
- current write owner and job emitter owner
- latest health checks for API / worker / scheduler lanes
- latest shadow/parity verdict bundle for the candidate domain

Suggested command set (adapt names to the eventual split topology):

```bash
nl -ba docs/backend-rust/route-owner-manifest-v0.md | sed -n '1,220p'
nl -ba docs/backend-rust/shadow-mirror-policy.md | sed -n '1,220p'
```

### Phase B — Controlled ownership flip

1. change traffic mode for the chosen domain from `python` to `rust-shadow` or
   the reviewed canary mode
2. verify the old Python producer/emitter is still the only production writer
3. verify the Rust lane is still non-destructive if the drill is shadow-only
4. capture the exact control-plane command, config diff, or manifest revision

**Hard rule:** if the flip requires rebuilding API/worker images, the drill
fails immediately because the deploy split prerequisite is not met.

### Phase C — Trigger rollback

1. apply the rollback condition (real mismatch or injected dry-run trigger)
2. flip route ownership back to Python
3. disable Rust write ownership for the domain
4. confirm Python is again the sole producer/emitter
5. confirm no dual scheduler/cron owner exists for the domain
6. capture timestamps for trigger and rollback completion

### Phase D — Post-rollback proof

Record all items below:

- Python health checks green after rollback
- Rust lane disabled or shadow-only as intended
- fresh requests or replay samples are served by Python again
- no new Rust-owned `AsyncJob` updates appear for the domain
- no cleanup or artifact owner ambiguity remains

## Evidence bundle requirements

Each drill execution must produce one evidence bundle containing:

- operator names and roles
- candidate domain name
- rollback trigger used
- control-plane change reference
- health-check output
- emitter shutdown / reactivation proof
- queue or job-state observation proving a single active writer
- post-rollback request or replay verdict
- overall pass/fail summary

Suggested storage locations:

- checked-in markdown summary under `docs/backend-rust/`
- linked command logs under approved team state artifacts
- linked parity evidence from fixture-backed or shadow-safe runs

For the currently approved narrow candidate domains, the evidence-bundle shape
may be bootstrapped from:

```bash
python scripts/render_backend_rust_rollback_drill_bundle.py \
  --candidate-domain chat_message_stream \
  --output docs/backend-rust/rollback-drill-dry-run-template.md
```

This generated file is a preparation artifact only. It does **not** count as a
recorded drill until real operator names, timestamps, commands, and post-
rollback proof are filled in from an executed dry-run.

## Current recorded execution

- `docs/backend-rust/chat-message-stream-rollback-drill-20260328.md` records
  one live gateway-only rollback/restore drill for the narrow
  `chat_message_stream` candidate-write lane.
- `docs/backend-rust/memory-writeback-rollback-drill-20260328.md` records one
  live gateway-only rollback drill for the narrow `memory_writeback`
  candidate-write lane.
- `docs/backend-rust/token-usage-rollback-drill-20260328.md` records one live
  gateway-only rollback/restore drill for the narrow `token_usage_ledger`
  candidate-write lane.
- Those recorded executions prove rollback without image rebuild for these
  internal candidate lanes only; they do **not** prove broad public `/api`
  cutover, storage/artifact ownership transfer, approved route-owner artifact
  status, or Phase 5 Python retirement.

## Pass criteria

The drill passes only if all statements below are true:

- rollback completes without image rebuild
- only one active write owner exists before and after rollback
- the rollback target (Python) serves the candidate domain again
- the Rust lane is visibly disabled or shadow-only after rollback
- the evidence bundle is complete enough for a reviewer to replay the decision

## Failure handling

If the drill fails:

1. stop any further ownership expansion for the candidate domain
2. record the failing step and first missing prerequisite
3. revert route ownership to Python
4. keep Rust production-write ownership disabled
5. update the route-owner manifest or control-plane artifacts before retrying

## Approval checklist

- [x] rollback triggers are explicit
- [x] switch steps are explicit
- [x] post-rollback proof requirements are explicit
- [x] evidence bundle location and contents are explicit
- [x] one dry-run execution recorded with real operator names and timestamps
  for the narrow chat_message_stream candidate lane
- [x] one dry-run execution recorded with real operator names and timestamps
  for the narrow memory_writeback candidate lane
- [x] one dry-run execution recorded with real operator names and timestamps
  for the narrow token_usage_ledger candidate lane
