#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
from pathlib import Path
from textwrap import dedent

SCRIPT_DIR = Path(__file__).resolve().parent

RUST_UPSTREAM_VALUE = "blackbox-rust-api:${RUST_API_PORT:-8080}"
REPO_ROOT = SCRIPT_DIR.parent
ENV_EXAMPLE_PATH = REPO_ROOT / ".env.example"
ROLLBACK_BUNDLE_SCRIPT = SCRIPT_DIR / "render_backend_rust_rollback_drill_bundle.py"


def load_candidate_domains() -> dict[str, dict[str, str]]:
    spec = importlib.util.spec_from_file_location(
        "render_backend_rust_rollback_drill_bundle",
        ROLLBACK_BUNDLE_SCRIPT,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.CANDIDATE_DOMAINS


CANDIDATE_DOMAINS = load_candidate_domains()


def load_env_defaults() -> dict[str, str]:
    values: dict[str, str] = {}
    for line in ENV_EXAMPLE_PATH.read_text().splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        values[key] = value
    return values


def render_bundle(candidate_domain: str) -> str:
    domain = CANDIDATE_DOMAINS[candidate_domain]
    env_defaults = load_env_defaults()
    env_example_value = env_defaults[domain["switch_env"]]
    return dedent(
        f"""\
        # Backend-rust route-owner switch dry-run template

        Status: dry-run switch template only (not an approved cutover)
        Date: <record-at-run>
        Candidate domain: {domain['label']}
        Route-owner manifest: `docs/backend-rust/route-owner-manifest-v0.md`
        Control-plane runbook: `docs/backend-rust/control-plane-rollback-runbook.md`
        Rollback drill plan: `docs/backend-rust/rollback-drill-plan.md`
        Rollback drill bundle template: `docs/backend-rust/rollback-drill-dry-run-template.md`
        Auth hybrid truth audit: `scripts/audit_backend_rust_auth_hybrid_truth.py`

        ## Scope and stop line

        - public route still owned by Python: `{domain['public_route']}`
        - narrow switch surface: `{domain['switch_env']}` via `{domain['internal_routes']}`
        - reviewed Rust lane value: `{RUST_UPSTREAM_VALUE}`
        - reviewed `.env.example` value: `{env_example_value}`
        - reviewed Python rollback value: `{domain['rollback_value']}`
        - stop line: this template does **not** approve broad `/api` cutover, storage/artifact ownership transfer, or Phase 5 Python retirement
        - current owner note: {domain['owner_note']}

        ## Preconditions checklist

        - [ ] deploy split artifacts reviewed
        - [ ] route-owner manifest still names Python as traffic owner and Python as rollback target for this domain
        - [ ] route-owner / rollback-owner runbook approval status checked
        - [ ] auth hybrid truth audit still passes and confirms `/api/v1/auth/*` stays on `AUTH_API_UPSTREAM` while broader `/api/` remains on `DEFAULT_API_UPSTREAM`
        - [ ] matching rollback drill bundle template prepared for this domain
        - [ ] operator names, env injection method, and evidence output location chosen

        ## Baseline capture commands

        ```bash
        nl -ba docs/backend-rust/route-owner-manifest-v0.md | sed -n '1,220p'
        nl -ba docs/backend-rust/control-plane-rollback-runbook.md | sed -n '1,220p'
        python3 scripts/audit_backend_rust_auth_hybrid_truth.py --artifacts-dir .omx/artifacts/auth-hybrid-truth-audit
        BLACKBOX_ENV_FILE=.env.example docker compose --env-file .env.example -f docker-compose.yml config \\
          | rg '{domain['switch_env']}|DEFAULT_API_UPSTREAM|RUST_API_UPSTREAM' -n
        rg -n '{domain['switch_env']}|{domain['internal_routes'].split(", ")[0]}' nginx.conf
        ```

        ## Planned Rust-owner switch

        - reviewed switch env: `{domain['switch_env']}`
        - reviewed Rust-owner value: `{RUST_UPSTREAM_VALUE}`
        - `.env.example` currently seeds `{domain['switch_env']}={env_example_value}`
        - operator command placeholder: `<fill with reviewed command that sets {domain['switch_env']}={RUST_UPSTREAM_VALUE} without rebuilding images>`
        - before/after config proof reference: `<fill-me>`

        ## Planned rollback switch

        - reviewed rollback target: `python`
        - reviewed Python-owner value: `{domain['rollback_value']}`
        - operator command placeholder: `<fill with reviewed command that sets {domain['switch_env']}={domain['rollback_value']} without rebuilding images>`
        - rollback proof reference: `<fill-me>`

        ## Evidence bundle

        - route-owner manifest revision: `<fill-me>`
        - control-plane change reference: `<fill-me>`
        - auth hybrid truth audit artifact: `.omx/artifacts/auth-hybrid-truth-audit/summary.json`
        - healthcheck output links: `<fill-me>`
        - parity or shadow verdict link: `<fill-me>`
        - active writer / emitter proof: `<fill-me>`
        - pass/fail verdict: `<fill-me>`

        ## Current limits

        This artifact is preparation only. It does **not** satisfy the approved route-owner / rollback-owner artifact gate by itself.
        """
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Render a backend-rust route-owner switch dry-run template.",
    )
    parser.add_argument(
        "--candidate-domain",
        choices=sorted(CANDIDATE_DOMAINS),
        default="chat_message_stream",
        help="Which narrow candidate domain to render the switch template for.",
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
