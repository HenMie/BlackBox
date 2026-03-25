# ADR template: Rust job semantics for BlackBox backend migration

Status: draft template
Date: 2026-03-25
Owner: TBD
Related plan: `.omx/plans/ralplan-backend-rust-rewrite-deliberative-20260325.md`

## Context

Current Python runtime evidence:
- `backend/app/taskiq_broker.py:1-20` uses `ListQueueBroker`
- `backend/app/taskiq_scheduler.py:1-8` uses `LabelScheduleSource`
- `backend/app/models/token_usage.py:54-67` stores shared AsyncJob state
- enqueue sites span chat writeback, memory rebuild, backup/export/restore,
  moments, diary, and admin cleanup

## Decision to make

Choose and document the Rust job runtime contract before any Rust production job
ownership begins.

## Required questions

### 1. Enqueue durability contract
- What counts as a successful enqueue?
- What persistence boundary must be crossed before success is returned?
- How is enqueue failure surfaced?

### 2. Retry policy
- max attempts by job class
- backoff strategy
- retryable vs terminal errors
- visibility of retry state to users/operators

### 3. Cron single-run semantics
- how duplicate cron execution is prevented across multiple instances
- lease/lock strategy
- operator-visible evidence for uniqueness

### 4. Idempotency contract
Per domain, specify idempotency key and side-effect boundary for:
- memory writeback
- memory rebuild
- moments
- diary
- backup
- export
- restore
- error-log cleanup

### 5. Queue naming / partitioning
- queue names by domain
- isolation boundaries
- priority classes if any

### 6. Failure visibility
- dead-letter or poison job handling
- operator alerting
- user-facing error contract
- AsyncJob state/result/error mapping

### 7. In-flight rollback policy
- what happens to jobs already claimed by Rust during rollback
- whether jobs are drained, retried on Python, or explicitly failed
- how duplicate completion is prevented

### 8. Old-emitter shutdown rule
- exact proof that Python stopped enqueueing a migrated domain
- required commands/logs/metrics

## Options considered
- keep TaskIQ-compatible semantics via bridge
- adopt Apalis after explicit parity proof
- adopt another runtime only if all above semantics remain explicit

## Decision
- TBD

## Consequences
- TBD

## Required evidence before approval
- mapped current Python semantics by domain
- replay/parity test results on representative jobs
- rollback drill for one job domain
