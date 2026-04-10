# Route-owner switch live exercise summary — 2026-03-28

Status: recorded live exercise for the current draft narrow candidate-write
switch scaffold only
Date: 2026-03-28
Operator: `chouann`
Observer: `chouann`
Session: `omx-1774609411156-4xbasm`

## Purpose

Summarize what the repo can now truthfully claim about the **current draft**
route-owner switch scaffold after the three recorded narrow rollback drills.

This document is **not** an approved cutover artifact. It exists to narrow the
remaining blocker from “is the scaffold operator-exercisable at all?” to “has
the reviewed route-owner / rollback-owner artifact been approved yet?”

## Exercised switch surface

The current draft narrow candidate-write scaffold has now been live exercised
for all three reviewed Phase 3 candidate domains:

<!-- markdownlint-disable MD013 -->
| Candidate domain | Switch env | Recorded drill |
| --- | --- | --- |
| `chat_message_stream` | `CHAT_API_UPSTREAM` | `chat-message-stream-rollback-drill-20260328.md` |
| `token_usage_ledger` | `TOKEN_USAGE_API_UPSTREAM` | `token-usage-rollback-drill-20260328.md` |
| `memory_writeback` | `MEMORY_WRITEBACK_API_UPSTREAM` | `memory-writeback-rollback-drill-20260328.md` |
<!-- markdownlint-enable MD013 -->

## What was exercised live

Across those three drills:

1. each switch used the reviewed `docker compose ... up -d --no-deps
   blackbox-gateway` control-plane apply path
2. only `blackbox-gateway` changed container id during the recorded
   rollback/restore operations
3. `blackbox-api`, `blackbox-rust-api`, and `blackbox-frontend` stayed fixed
4. the Python rollback targets and Rust restore/baseline targets all served
   their intended narrow candidate-write surfaces with real DB-side effects

## What this now proves

The current draft narrow candidate-write switch scaffold is **operator-
exercisable** for:

- `chat_message_stream`
- `token_usage_ledger`
- `memory_writeback`

It is therefore no longer accurate to describe the scaffold as merely
unexercised preparation. The remaining gap is the **approval status** of the
route-owner / rollback-owner artifact, not whether the narrow switch scaffold
can be toggled live.

## Hard stop line

This summary does **not** prove:

- broad public `/api` route-owner cutover
- public `/api/v1/conversations` SSE ownership transfer
- public `/api/v1/usage/tokens` ownership transfer
- storage/artifact ownership handoff
- approved route-owner / rollback-owner sign-off
- Phase 5 Python retirement

The scaffold remains a **draft narrow candidate-write scaffold** even though it
has now been exercised live.
