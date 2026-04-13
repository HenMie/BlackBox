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

    def assert_healthcheck_uses_python_http_probe(self, service: str, url_fragment: str) -> None:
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
        self.assertIn('test: ["CMD-SHELL", "python -c \\"import sys, urllib.request;', body)
        self.assertIn(url_fragment, body)
        self.assertNotIn("curl -fsS", body)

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

    def test_blackbox_api_healthcheck_does_not_depend_on_curl(self) -> None:
        self.assert_healthcheck_uses_python_http_probe(
            "blackbox-api",
            "http://127.0.0.1:${BACKEND_PORT:-8000}/health",
        )

    def test_blackbox_rust_api_healthcheck_does_not_depend_on_curl(self) -> None:
        self.assert_healthcheck_uses_python_http_probe(
            "blackbox-rust-api",
            "http://127.0.0.1:${RUST_API_PORT:-8080}/health",
        )

    def test_blackbox_gateway_healthcheck_does_not_depend_on_curl(self) -> None:
        self.assert_healthcheck_uses_python_http_probe(
            "blackbox-gateway",
            "http://127.0.0.1:3000/healthz",
        )

    def test_blackbox_api_waits_for_rust_memory_writeback_worker(self) -> None:
        self.assert_depends_on_service_started(
            "blackbox-api",
            "blackbox-rust-memory-writeback-worker",
        )

    def test_blackbox_api_waits_for_rust_memory_rebuild_worker(self) -> None:
        self.assert_depends_on_service_started(
            "blackbox-api",
            "blackbox-rust-memory-rebuild-worker",
        )

    def test_blackbox_gateway_waits_for_rust_memory_writeback_worker(self) -> None:
        self.assert_depends_on_service_started(
            "blackbox-gateway",
            "blackbox-rust-memory-writeback-worker",
        )

    def test_blackbox_gateway_waits_for_rust_memory_rebuild_worker(self) -> None:
        self.assert_depends_on_service_started(
            "blackbox-gateway",
            "blackbox-rust-memory-rebuild-worker",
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


if __name__ == "__main__":
    unittest.main()
