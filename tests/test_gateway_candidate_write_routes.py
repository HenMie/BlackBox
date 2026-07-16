import re
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
NGINX_CONF = REPO_ROOT / "nginx.conf"
DOCKER_COMPOSE = REPO_ROOT / "docker-compose.yml"


class GatewayCandidateWriteRouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = NGINX_CONF.read_text()
        cls.compose = DOCKER_COMPOSE.read_text()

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

    def test_candidate_write_prefix_is_not_publicly_proxied(self) -> None:
        pattern = re.compile(
            r"location \^~ /_internal/candidate-write/ \{(?P<body>.*?)\n\s*\}",
            re.DOTALL,
        )
        match = pattern.search(self.text)
        self.assertIsNotNone(match, "missing public candidate-write deny block")
        body = match.group("body")
        self.assertIn("return 404;", body)
        self.assertNotIn("proxy_pass", body)

    def test_candidate_write_base_path_is_not_publicly_proxied(self) -> None:
        pattern = re.compile(
            r"location = /_internal/candidate-write \{(?P<body>.*?)\n\s*\}",
            re.DOTALL,
        )
        match = pattern.search(self.text)
        self.assertIsNotNone(match, "missing public candidate-write base deny block")
        body = match.group("body")
        self.assertIn("return 404;", body)
        self.assertNotIn("proxy_pass", body)

    def test_candidate_write_exact_proxy_exceptions_are_absent(self) -> None:
        self.assertNotRegex(
            self.text,
            r"location\s*=\s*/_internal/candidate-write/",
        )

    def test_public_runtime_containers_do_not_receive_internal_service_token(self) -> None:
        for service, next_service in (
            ("blackbox-frontend", "blackbox-rust-api"),
            ("blackbox-gateway", None),
        ):
            with self.subTest(service=service):
                end = (
                    rf"(?=\n  {re.escape(next_service)}:)" if next_service else r"\Z"
                )
                match = re.search(
                    rf"^  {re.escape(service)}:(?P<body>.*?){end}",
                    self.compose,
                    re.MULTILINE | re.DOTALL,
                )
                self.assertIsNotNone(match, f"missing compose service {service}")
                self.assertIn(
                    'BLACKBOX_INTERNAL_SERVICE_TOKEN: ""',
                    match.group("body"),
                )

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
            r'location ~ "\^/api/v1/data/jobs/\[0-9A-Fa-f\]\{8\}-'
            r'\[0-9A-Fa-f\]\{4\}-\[0-9A-Fa-f\]\{4\}-'
            r'\[0-9A-Fa-f\]\{4\}-\[0-9A-Fa-f\]\{12\}\$" '
            r"\{(?P<body>.*?)\n\s*\}",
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
