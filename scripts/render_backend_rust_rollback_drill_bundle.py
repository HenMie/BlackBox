#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path
from textwrap import dedent

CANDIDATE_DOMAINS = {
    "chat_message_stream": {
        "label": "chat message stream write path",
        "switch_env": "CHAT_API_UPSTREAM",
        "public_route": "/api/v1/conversations",
        "internal_routes": "/_internal/candidate-write/message-start, /_internal/candidate-write/chat-finalize, /_internal/candidate-write/message-content",
        "owner_note": "Public conversations SSE traffic still lands on Python; only the narrow write-producing internals are switchable.",
        "rollback_value": "blackbox-api:${BACKEND_PORT:-8000}",
    },
    "token_usage_ledger": {
        "label": "token usage ledger write path",
        "switch_env": "TOKEN_USAGE_API_UPSTREAM",
        "public_route": "/api/v1/usage/tokens",
        "internal_routes": "/_internal/candidate-write/token-usage",
        "owner_note": "The public token-usage read/manual aggregate prefix is now rollback-scoped through TOKEN_USAGE_API_UPSTREAM; the broader token ledger write lane remains narrow and does not transfer chat/conversation ownership, broad /api, scheduler ownership, or Python retirement.",
        "rollback_value": "blackbox-api:${BACKEND_PORT:-8000}",
    },
    "memory_writeback": {
        "label": "memory writeback producer / consumer primitives",
        "switch_env": "MEMORY_WRITEBACK_API_UPSTREAM",
        "public_route": "/api/v1/memory",
        "internal_routes": "/_internal/candidate-write/memory-writeback*",
        "owner_note": "Python still owns memory CRUD, rebuild runtime, and the auto-fill/result-shaping follow-up subset; Rust already closes terminal skipped/error statuses directly, and only the narrow writeback internals are switchable.",
        "rollback_value": "blackbox-api:${BACKEND_PORT:-8000}",
    },
}


def render_bundle(candidate_domain: str) -> str:
    domain = CANDIDATE_DOMAINS[candidate_domain]
    return dedent(
        f"""\
        # Backend-rust rollback drill dry-run bundle template

        Status: dry-run template only (not an executed drill)
        Date: <record-at-run>
        Candidate domain: {domain['label']}
        Route-owner manifest: `docs/backend-rust/route-owner-manifest-v0.md`
        Rollback plan: `docs/backend-rust/rollback-drill-plan.md`
        Shadow policy: `docs/backend-rust/shadow-mirror-policy.md`
        Control-plane runbook: `docs/backend-rust/control-plane-rollback-runbook.md`
        Auth hybrid truth audit: `scripts/audit_backend_rust_auth_hybrid_truth.py`

        ## Operator roles

        - route owner: `<fill-me>`
        - write owner: `<fill-me>`
        - rollback owner: `<fill-me>`
        - observer: `<fill-me>`

        ## Scope and stop line

        - drill target: `{domain['label']}`
        - public route still owned by Python: `{domain['public_route']}`
        - narrow switch surface: `{domain['switch_env']}` via `{domain['internal_routes']}`
        - rollback target remains: `python`
        - stop line: this template does **not** approve broad `/api` cutover, storage/artifact ownership transfer, or Phase 5 Python retirement
        - current owner note: {domain['owner_note']}

        ## Preconditions checklist

        - [ ] deploy split artifacts reviewed
        - [ ] route-owner manifest still names a single production owner and rollback target
        - [ ] job semantics ADR approved
        - [ ] storage migration ADR approved
        - [ ] shadow / mirror policy approved for this candidate domain
        - [ ] auth hybrid truth audit still passes so `/api/v1/auth/*` remains a narrow route-family exception instead of silent broad `/api/` drift
        - [ ] operator names, timestamps, and evidence output location chosen

        ## Baseline capture commands

        ```bash
        nl -ba docs/backend-rust/route-owner-manifest-v0.md | sed -n '1,220p'
        nl -ba docs/backend-rust/shadow-mirror-policy.md | sed -n '1,220p'
        nl -ba docs/backend-rust/control-plane-rollback-runbook.md | sed -n '1,220p'
        python3 scripts/audit_backend_rust_auth_hybrid_truth.py --artifacts-dir .omx/artifacts/auth-hybrid-truth-audit
        BLACKBOX_ENV_FILE=.env.example docker compose --env-file .env.example -f docker-compose.yml config \
          | rg '{domain['switch_env']}|DEFAULT_API_UPSTREAM|RUST_API_UPSTREAM' -n
        ```

        ## Planned ownership flip

        - reviewed switch env: `{domain['switch_env']}`
        - preferred initial mode: `shadow` or reviewed canary-only internal route selection
        - production public route owner must remain Python unless a separately approved cutover artifact exists
        - operator control-plane change reference: `<fill-me>`
        - operator command placeholder: `<fill with reviewed command that changes {domain['switch_env']} without rebuilding images>`

        ## Rollback trigger used

        - [ ] parity mismatch above threshold
        - [ ] Rust lane healthcheck failed after flip
        - [ ] evidence of dual producer / dual writer
        - [ ] storage or cleanup authority ambiguity
        - [ ] operator could not prove active write owner quickly enough

        ## Rollback command placeholder

        - reset `{domain['switch_env']}` to `{domain['rollback_value']}` or other reviewed Python-owned value
        - disable any Rust write mode specific to this candidate domain
        - capture the exact rollback command/log reference: `<fill-me>`

        ## Post-rollback proof

        - [ ] Python healthchecks green
        - [ ] Rust lane disabled or shadow-only again
        - [ ] fresh request or replay served by Python-owned lane again
        - [ ] no dual writer / dual emitter evidence remains
        - [ ] storage/artifact ownership still singular

        ## Evidence bundle

        - route-owner manifest revision: `<fill-me>`
        - control-plane change reference: `<fill-me>`
        - rollback trigger used: `<fill-me>`
        - trigger timestamp: `<fill-me>`
        - rollback completion timestamp: `<fill-me>`
        - auth hybrid truth audit artifact: `.omx/artifacts/auth-hybrid-truth-audit/summary.json`
        - healthcheck output links: `<fill-me>`
        - write-owner proof: `<fill-me>`
        - post-rollback request or replay proof: `<fill-me>`
        - pass/fail verdict: `<fill-me>`

        ## Current limits

        This artifact is preparation only. It does **not** satisfy the “recorded rollback drill with real operator names and timestamps” gate by itself.
        """
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Render a backend-rust rollback drill dry-run bundle template.",
    )
    parser.add_argument(
        "--candidate-domain",
        choices=sorted(CANDIDATE_DOMAINS),
        default="chat_message_stream",
        help="Which narrow candidate domain to render the template for.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Optional output path. Defaults to stdout when omitted.",
    )
    args = parser.parse_args()

    content = render_bundle(args.candidate_domain)
    if args.output is None:
        print(content, end="")
        return

    args.output.write_text(content)


if __name__ == "__main__":
    main()
