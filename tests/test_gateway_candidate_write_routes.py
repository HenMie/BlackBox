import re
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
NGINX_CONF = REPO_ROOT / "nginx.conf"


class GatewayCandidateWriteRouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = NGINX_CONF.read_text()

    def assert_location_uses_upstream(self, path: str, upstream_var: str) -> None:
        pattern = re.compile(
            rf"location = {re.escape(path)} \{{(?P<body>.*?)\n\s*\}}",
            re.DOTALL,
        )
        match = pattern.search(self.text)
        self.assertIsNotNone(match, f"missing location block for {path}")
        body = match.group("body")
        self.assertIn(
            f"proxy_pass http://${{{upstream_var}}};",
            body,
            f"{path} should proxy to {upstream_var}",
        )

    def test_candidate_write_chat_routes_use_chat_upstream(self) -> None:
        for path in (
            "/_internal/candidate-write/message-start",
            "/_internal/candidate-write/chat-finalize",
            "/_internal/candidate-write/message-content",
            "/_internal/candidate-write/message-cancel",
        ):
            with self.subTest(path=path):
                self.assert_location_uses_upstream(path, "CHAT_API_UPSTREAM")

    def test_candidate_write_token_usage_route_uses_token_upstream(self) -> None:
        self.assert_location_uses_upstream(
            "/_internal/candidate-write/token-usage",
            "TOKEN_USAGE_API_UPSTREAM",
        )

    def test_candidate_write_memory_writeback_routes_use_memory_upstream(self) -> None:
        for path in (
            "/_internal/candidate-write/memory-writeback",
            "/_internal/candidate-write/memory-writeback-prepare",
            "/_internal/candidate-write/memory-writeback-store",
            "/_internal/candidate-write/memory-writeback-progress",
            "/_internal/candidate-write/memory-writeback-embed",
            "/_internal/candidate-write/text-generate",
            "/_internal/candidate-write/memory-writeback-compress",
            "/_internal/candidate-write/memory-writeback-execute",
        ):
            with self.subTest(path=path):
                self.assert_location_uses_upstream(path, "MEMORY_WRITEBACK_API_UPSTREAM")

    def test_backup_shadow_read_routes_use_backup_upstream(self) -> None:
        for path in (
            "/_internal/backup/job-status/lookup",
            "/_internal/backup/export-history/lookup",
            "/_internal/backup/list/lookup",
        ):
            with self.subTest(path=path):
                self.assert_location_uses_upstream(path, "BACKUP_READ_API_UPSTREAM")

    def test_backup_public_read_get_family_uses_backup_upstream(self) -> None:
        for path in (
            "/api/v1/data/backups",
            "/api/v1/data/exports",
        ):
            with self.subTest(path=path):
                self.assert_location_uses_upstream(path, "BACKUP_READ_API_UPSTREAM")

        pattern = re.compile(
            r"location ~ \^/api/v1/data/jobs/\[0-9A-Fa-f-\]\+\$ \{(?P<body>.*?)\n\s*\}",
            re.DOTALL,
        )
        match = pattern.search(self.text)
        self.assertIsNotNone(match, "missing location block for backup public job-status route")
        self.assertIn(
            "proxy_pass http://${BACKUP_READ_API_UPSTREAM};",
            match.group("body"),
        )


if __name__ == "__main__":
    unittest.main()
