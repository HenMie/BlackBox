import re
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
DOCKER_COMPOSE = REPO_ROOT / "docker-compose.yml"


class RuntimeHealthcheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = DOCKER_COMPOSE.read_text()
        cls.lines = cls.text.splitlines()

    def assert_healthcheck_uses_curl(self, service: str, url_fragment: str) -> None:
        start = None
        for idx, line in enumerate(self.lines):
            if line == f"  {service}:":
                start = idx + 1
                break
        self.assertIsNotNone(start, f"missing service block for {service}")

        body_lines: list[str] = []
        for line in self.lines[start:]:
            if re.match(r"^  [A-Za-z0-9_-]+:$", line):
                break
            body_lines.append(line)
        body = "\n".join(body_lines)
        self.assertIn('test: ["CMD-SHELL", "curl -fsS', body)
        self.assertIn(url_fragment, body)

    def assert_depends_on_service_started(self, service: str, dependency: str) -> None:
        start = None
        for idx, line in enumerate(self.lines):
            if line == f"  {service}:":
                start = idx + 1
                break
        self.assertIsNotNone(start, f"missing service block for {service}")

        body_lines: list[str] = []
        for line in self.lines[start:]:
            if re.match(r"^  [A-Za-z0-9_-]+:$", line):
                break
            body_lines.append(line)
        body = "\n".join(body_lines)
        self.assertIn("    depends_on:", body, f"{service} should declare depends_on")
        self.assertRegex(
            body,
            rf"{re.escape(f'      {dependency}:')}\n\s+condition: service_started",
            f"{service} should wait for {dependency} to start",
        )

    def test_blackbox_rust_api_healthcheck_uses_rust_runtime_dependency(self) -> None:
        self.assert_healthcheck_uses_curl(
            "blackbox-rust-api",
            "http://127.0.0.1:${RUST_API_PORT:-8080}/health",
        )

    def test_blackbox_gateway_healthcheck_uses_web_runtime_dependency(self) -> None:
        self.assert_healthcheck_uses_curl(
            "blackbox-gateway",
            "http://127.0.0.1:3000/healthz",
        )

    def test_blackbox_gateway_waits_for_rust_export_worker(self) -> None:
        self.assert_depends_on_service_started(
            "blackbox-gateway",
            "blackbox-rust-export-worker",
        )

    def test_blackbox_gateway_exports_backup_read_upstream(self) -> None:
        self.assertRegex(
            self.text,
            r"BACKUP_READ_API_UPSTREAM: \$\{BACKUP_READ_API_UPSTREAM:-blackbox-rust-api:\$\{RUST_API_PORT:-8080\}\}",
        )

    def test_compose_uses_two_project_image_families(self) -> None:
        self.assertIn("target: rust-runtime", self.text)
        self.assertIn("target: web-runtime", self.text)
        self.assertIn("chouann/blackbox-rust:${BLACKBOX_VERSION:-latest}", self.text)
        self.assertIn("chouann/blackbox-web:${BLACKBOX_VERSION:-latest}", self.text)
        self.assertNotIn('profiles: ["python-rollback"]', self.text)
        deploy_overrides = set(
            re.findall(r"BLACKBOX_[A-Z0-9_]+_(?:BUILD_TARGET|IMAGE)", self.text)
        )
        self.assertEqual(deploy_overrides, {"BLACKBOX_RUST_IMAGE", "BLACKBOX_WEB_IMAGE"})


if __name__ == "__main__":
    unittest.main()
