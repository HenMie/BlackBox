#!/usr/bin/env python3
"""Deterministic regression tests for EVO-INFRA-01 (E2E, Docker, Nginx, Compose, CI, Docs)."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def _read(rel: str) -> str:
    return (REPO_ROOT / rel).read_text(encoding="utf-8")


class TestInfraConfigRegressions(unittest.TestCase):
    def test_playwright_makefile_targets_exist(self) -> None:
        pw_cfg = _read("e2e/playwright.config.ts")
        makefile = _read("Makefile")

        make_targets = set(re.findall(r"^([a-zA-Z0-9_-]+):", makefile, re.M))
        invoked_targets = re.findall(r"\bmake\s+([a-zA-Z0-9_-]+)", pw_cfg)

        self.assertTrue(invoked_targets, "playwright.config.ts should invoke Makefile targets")
        self.assertNotIn("dev-rust-api", invoked_targets)
        self.assertIn("dev-api", invoked_targets)
        missing = [t for t in invoked_targets if t not in make_targets]
        self.assertEqual(missing, [], f"Missing Makefile targets: {missing}")

    def test_admin_users_spec_avoids_unscoped_strict_mode_locator(self) -> None:
        spec = _read("e2e/tests/admin-users.spec.ts")
        self.assertNotIn("adminPage.getByText(email)", spec)
        self.assertIn('locator("table tbody tr"', spec)
        self.assertIn("getByText(email, { exact: true })", spec)
        # Cleanup inside finally must catch transport errors instead of masking try failures
        finally_match = re.search(r"\}\s*finally\s*\{([\s\S]*?)\n    \}", spec)
        self.assertIsNotNone(finally_match, "Expected finally cleanup block in admin-users.spec.ts")
        finally_body = finally_match.group(1)
        self.assertIn("try {", finally_body)
        self.assertIn("catch", finally_body)
        self.assertIn("if (deleteError)", spec)

    def test_admin_navigation_spec_replaces_all_slashes(self) -> None:
        spec = _read("e2e/tests/admin-navigation.spec.ts")
        self.assertNotIn('.replace("/",', spec)
        self.assertTrue(
            r'.replace(/\//g, "\\/")' in spec or '.replaceAll("/", "\\\\/")' in spec,
            "admin-navigation.spec.ts must replace all '/' occurrences in section URLs",
        )

    def test_login_page_object_scopes_error_alert_to_form(self) -> None:
        login_page = _read("e2e/pages/login.page.ts")
        self.assertIn('form [role="alert"]', login_page)

    def test_dockerignore_excludes_heavy_and_sensitive_paths(self) -> None:
        dockerignore = _read(".dockerignore")
        entries = {
            line.strip().rstrip("/")
            for line in dockerignore.splitlines()
            if line.strip() and not line.strip().startswith("#")
        }
        required = {
            "rust/target",
            "ios",
            "backend",
            "build",
            "data",
            "storage",
            "tmp",
            "reports",
            "docs",
            "node_modules",
            "**/node_modules",
            "frontend/tsconfig.tsbuildinfo",
            ".coverage",
            ".omx",
            ".cursor",
            ".playwright-mcp",
            ".venv",
            "evolution",
            ".git",
            ".env",
            ".env.*",
        }
        missing = sorted(required - entries)
        self.assertEqual(missing, [], f".dockerignore missing entries: {missing}")

        dockerfile = _read("Dockerfile")
        for excluded in ("docs/", "ios/", "backend/", "storage/", "data/", "build/", "tmp/"):
            self.assertNotRegex(
                dockerfile,
                rf"(?m)^COPY\s+(?:--\S+\s+)*{re.escape(excluded)}",
                f"Dockerfile must not COPY excluded path {excluded}",
            )

    def test_ci_frontend_job_runs_lint_typecheck_and_tests(self) -> None:
        ci_yml = _read(".github/workflows/ci.yml")
        match = re.search(r"test-frontend:[\s\S]*?(?=\n  [a-zA-Z0-9_-]+:|\Z)", ci_yml)
        self.assertIsNotNone(match, "test-frontend job not found in .github/workflows/ci.yml")
        fe_job = match.group(0)
        self.assertIn("npm run lint", fe_job)
        self.assertIn("npx next typegen", fe_job)
        self.assertIn("npx tsc --noEmit", fe_job)
        self.assertIn("npm test", fe_job)
        self.assertIn("python3 -m unittest discover -s tests/infra -v", ci_yml)

    def test_compose_prod_initializes_storage_ownership_for_non_root_rust(self) -> None:
        compose = _read("docker-compose.yml")
        init_match = re.search(
            r"(?m)^  blackbox-storage-init:\n([\s\S]*?)(?=^  [a-zA-Z0-9_-]+:|\Z)",
            compose,
        )
        self.assertIsNotNone(init_match, "blackbox-storage-init service missing in docker-compose.yml")
        init_body = init_match.group(1)
        self.assertIn('user: "0:0"', init_body)
        self.assertIn('restart: "no"', init_body)
        self.assertIn("./storage:/app/storage", init_body)
        self.assertIn("chown -R 10001:10001 /app/storage", init_body)

        for svc in ("blackbox-api", "blackbox-worker", "blackbox-scheduler"):
            svc_match = re.search(
                rf"(?m)^  {svc}:\n([\s\S]*?)(?=^  [a-zA-Z0-9_-]+:|\Z)",
                compose,
            )
            self.assertIsNotNone(svc_match, f"{svc} missing in docker-compose.yml")
            svc_body = svc_match.group(1)
            self.assertRegex(
                svc_body,
                r"blackbox-storage-init:\s*\n\s+condition:\s*service_completed_successfully",
                f"{svc} must wait for blackbox-storage-init completion",
            )

    def test_web_entrypoint_strips_trailing_slashes_from_upstreams(self) -> None:
        entrypoint = _read("docker-entrypoint-web.sh")
        self.assertIn('FRONTEND_UPSTREAM="${FRONTEND_UPSTREAM%/}"', entrypoint)
        self.assertIn('RUST_API_UPSTREAM="${RUST_API_UPSTREAM%/}"', entrypoint)

    def test_dockerfile_runtime_stages_run_as_non_root_with_writable_paths(self) -> None:
        dockerfile = _read("Dockerfile")
        stages = re.split(r"(?m)^FROM\s+", dockerfile)[1:]
        stage_map: dict[str, str] = {}
        for stage in stages:
            header = stage.splitlines()[0]
            m = re.search(r"\bAS\s+([a-zA-Z0-9_-]+)", header, re.I)
            if m:
                stage_map[m.group(1)] = stage

        for stage_name in ("web-runtime", "rust-runtime"):
            self.assertIn(stage_name, stage_map)
            body = stage_map[stage_name]
            self.assertIn("groupadd", body)
            self.assertIn("useradd", body)
            self.assertRegex(body, r"(?m)^USER\s+blackbox\s*$")
            self.assertIn("chown -R blackbox:blackbox", body)

        self.assertIn("/app/storage", stage_map["rust-runtime"])
        self.assertIn("/etc/nginx/nginx.conf", stage_map["web-runtime"])
        self.assertIn("/var/lib/nginx", stage_map["web-runtime"])
        self.assertIn("/var/log/nginx", stage_map["web-runtime"])

    def test_nginx_conf_hardened_and_inherits_security_headers(self) -> None:
        nginx = _read("nginx.conf")

        # Balanced braces
        self.assertEqual(nginx.count("{"), nginx.count("}"))

        # No stale env directives
        self.assertNotRegex(nginx, r"(?m)^\s*env\s+(?:FRONTEND|RUST_API)_UPSTREAM;")

        # Core security directives
        self.assertIn("server_tokens off;", nginx)
        self.assertIn('add_header X-Frame-Options "DENY" always;', nginx)
        self.assertIn('add_header X-Content-Type-Options "nosniff" always;', nginx)
        self.assertIn('add_header Referrer-Policy "strict-origin-when-cross-origin" always;', nginx)

        # Dynamic DNS resolution + variable proxy_pass
        self.assertRegex(nginx, r"resolver\s+127\.0\.0\.11\b[^;]*valid=30s;")
        self.assertIn('set $upstream_rust_api "${RUST_API_UPSTREAM}";', nginx)
        self.assertIn('set $upstream_frontend "${FRONTEND_UPSTREAM}";', nginx)
        self.assertIn("proxy_pass http://$upstream_rust_api;", nginx)
        self.assertIn("proxy_pass http://$upstream_frontend;", nginx)
        self.assertNotIn("proxy_pass http://${", nginx)

        # WebSocket Connection map instead of hardcoded upgrade
        self.assertRegex(
            nginx,
            r"map\s+\$http_upgrade\s+\$connection_upgrade\s*\{[\s\S]*default\s+upgrade;[\s\S]*''\s+close;[\s\S]*\}",
        )
        self.assertNotIn('proxy_set_header Connection "upgrade";', nginx)
        self.assertIn("proxy_set_header Connection $connection_upgrade;", nginx)

        # Child location blocks must not declare add_header (which drops server-level security headers)
        locations = re.findall(r"location\s+[^{]+\{([^}]*)\}", nginx)
        self.assertGreaterEqual(len(locations), 4)
        for loc_body in locations:
            self.assertNotIn(
                "add_header",
                loc_body,
                "Child location block with add_header drops server-level security headers",
            )

        # Frontend location forwards standard client IP / proto headers
        root_loc = re.search(r"location\s+/\s*\{([^}]*)\}", nginx)
        self.assertIsNotNone(root_loc)
        root_body = root_loc.group(1)
        for header in ("X-Real-IP", "X-Forwarded-For", "X-Forwarded-Proto"):
            self.assertIn(header, root_body)

    def test_compose_dev_binds_all_ports_to_loopback(self) -> None:
        compose = _read("docker-compose.dev.yml")
        in_ports = False
        port_bindings: list[str] = []
        for raw_line in compose.splitlines():
            stripped = raw_line.strip()
            if stripped == "ports:":
                in_ports = True
                continue
            if in_ports:
                if stripped.startswith("-"):
                    binding = stripped.lstrip("-").strip().strip('"').strip("'")
                    port_bindings.append(binding)
                elif stripped and not stripped.startswith("#"):
                    in_ports = False

        self.assertEqual(len(port_bindings), 3, f"Expected 3 dev service ports, got {port_bindings}")
        for binding in port_bindings:
            self.assertTrue(
                binding.startswith("127.0.0.1:"),
                f"Dev port binding must be loopback-only (127.0.0.1:...), found: {binding}",
            )

    def test_frontend_readme_matches_admin_only_rust_architecture(self) -> None:
        readme = _read("frontend/README.md")
        self.assertIn("Administrator Console", readme)
        self.assertIn("SQLx migrations", readme)
        self.assertIn("src/app/admin/layout.tsx", readme)
        self.assertIn("src/components/admin/model-providers-workspace.tsx", readme)
        for stale in ("Alembic", "app-layout.tsx", "settings-workspace.tsx", "src/app/social/page.tsx"):
            self.assertNotIn(stale, readme)


if __name__ == "__main__":
    unittest.main()
