# Phase C read internalization record — 2026-04-11

Status: repo-backed Phase C read/control-plane internalization record
Date: 2026-04-11
Owner: leader
Related plan:
`.omx/plans/phase-c-read-internalization-20260411.md`

## Purpose

Freeze the exact repo-backed truth for the full Phase C read/internalization
scope after the landed C1/C2/C3 slices.

This artifact **does** claim:

- the already-landed vectors-only `memory_rebuild_runtime` slice remains part
  of Phase C truth
- Rust internal parity / control-plane read contracts now cover provider
  credentials, model presets, prompt templates / schemes / settings models,
  characters, conversations, and message history
- the shared fixture-backed parity corpus is now consumed by both Python
  contract tests and Rust `api-shell` tests for those read surfaces

This artifact does **not** claim:

- public `/api/v1/providers/credentials`, `/api/v1/prompts`,
  `/api/v1/prompt-schemes`, `/api/v1/model-presets`, or
  `/api/v1/settings/models` cutover
- public `/api/v1/conversations` list/detail/history cutover
- conversation/streaming message send or SSE ownership transfer
- broad public `/api/v1/memory` cutover or full `memory_rebuild_runtime`
  domain handoff
- admin/settings write transfer
- storage/artifact ownership handoff
- Python retirement

## Current verdict

1. **C1 memory slice remains narrow and truthful.**
   - the vectors-only `memory_rebuild_runtime` lane stays Rust-owned
   - the narrower memory-runtime proof remains recorded in
     `memory-rebuild-runtime-phase-c-blockers-20260331.md`
   - `table_fill` / `all` plus public `/api/v1/memory` ingress remain
     Python-owned

2. **C2 provider / model / prompt read contracts are now internalized on Rust
   parity/control-plane surfaces.**
   - provider credential list parity:
     `rust/crates/api-shell/src/provider_credential_read_contracts.rs`
   - model preset list/detail parity:
     `rust/crates/api-shell/src/model_preset_read_contracts.rs`
   - prompt template / prompt scheme / settings-model read parity:
     `rust/crates/api-shell/src/prompt_read_contracts.rs`

3. **C3 character / conversation read contracts are now internalized on Rust
   parity/control-plane surfaces.**
   - character list/detail parity:
     `rust/crates/api-shell/src/character_read_contracts.rs`
   - conversation list/detail parity:
     `rust/crates/api-shell/src/conversation_read_contracts.rs`
   - message history parity:
     `rust/crates/api-shell/src/message_history_read_contracts.rs`

4. **C4 fixture-backed verification is now shared across Python and Rust.**
   - shared fixtures live under `backend/tests/fixtures/rust_parity/`
   - Python contract tests live under `backend/tests/contracts/`
   - Rust parity payload + internal route tests live in
     `rust/crates/api-shell/src/app.rs`

## Internal Rust surfaces landed in Phase C

The current landed internal parity/control-plane read routes are:

- `/_internal/providers/credentials/read-contracts`
- `/_internal/model-presets/read-contracts`
- `/_internal/prompts/read-contracts`
- `/_internal/characters/read-contracts`
- `/_internal/conversations/read-contracts`
- `/_internal/conversations/message-history/read-contracts`

These routes are repo-backed truth sources for parity / contract verification
only. They are not public route-owner transfer proof.

## Public owner boundary remains unchanged

`docs/backend-rust/route-owner-manifest-v0.md` still keeps:

- `/api/v1/providers/credentials` on Python
- `/api/v1/prompts`, `/api/v1/prompt-schemes`, `/api/v1/model-presets`, and
  `/api/v1/settings/models` on Python
- `/api/v1/conversations` on Python
- `/api/v1/memory` on Python public ingress

Phase C therefore increases Rust read/control-plane truth coverage without
changing public traffic ownership.

## Verification hooks linked to this artifact

Phase C is repo-backed by focused verification over:

- Rust:
  - `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell provider_credential_read -- --nocapture`
  - `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell model_preset_read -- --nocapture`
  - `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell prompt_read -- --nocapture`
  - `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell conversation_read -- --nocapture`
  - `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell message_history_read -- --nocapture`
  - `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell parity_contracts -- --nocapture`
  - `cargo check --manifest-path rust/Cargo.toml -p blackbox-api-shell --quiet`
- Python:
  - `cd backend && uv run --python /opt/homebrew/opt/python@3.13/libexec/bin/python3 --with-requirements requirements-test.txt pytest tests/contracts/test_provider_credential_read_contracts.py tests/contracts/test_model_preset_read_contracts.py tests/contracts/test_prompt_read_contracts.py tests/contracts/test_conversation_read_contracts.py tests/contracts/test_message_history_read_contracts.py -q`
- diff hygiene:
  - `git diff --check`

## Exact stop-line after Phase C

The truthful next step after Phase C is **not** to narrate broad public route
cutover or Python retirement. The truthful next step is to carry these read /
control-plane slices forward into later Phase D/E/F work without overclaiming:

- public route ownership transfer
- write ownership transfer
- SSE ownership transfer
- storage/artifact handoff
- Phase 5 decommission
