import re
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
NGINX_CONF = REPO_ROOT / "nginx.conf"
DOCKER_ENTRYPOINT = REPO_ROOT / "docker-entrypoint.sh"
GATEWAY_DEFAULTS = {
    "FRONTEND_UPSTREAM": "blackbox-frontend:3001",
    "DEFAULT_API_UPSTREAM": "blackbox-api:8000",
    "RUST_API_UPSTREAM": "blackbox-rust-api:8080",
    "CHAT_API_UPSTREAM": "blackbox-rust-api:8080",
    "TOKEN_USAGE_API_UPSTREAM": "blackbox-rust-api:8080",
    "MEMORY_WRITEBACK_API_UPSTREAM": "blackbox-rust-api:8080",
    "BACKUP_READ_API_UPSTREAM": "blackbox-rust-backup-shadow:48080",
    "AUTH_API_UPSTREAM": "blackbox-rust-api:8080",
}


class GatewayRuntimeContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.nginx_conf = NGINX_CONF.read_text()
        cls.entrypoint = DOCKER_ENTRYPOINT.read_text()
        cls.rendered_gateway_conf = cls.nginx_conf
        for name, value in GATEWAY_DEFAULTS.items():
            cls.rendered_gateway_conf = cls.rendered_gateway_conf.replace(
                f"${{{name}}}",
                value,
            )

    def test_gateway_template_does_not_embed_daemon_directive(self) -> None:
        self.assertNotIn("daemon off;", self.nginx_conf)
        self.assertIn("worker_processes auto;", self.nginx_conf)

    def test_gateway_launch_paths_keep_daemon_off_at_process_entry(self) -> None:
        self.assertIn("run_gateway()", self.entrypoint)
        self.assertIn("render_nginx_config", self.entrypoint)
        self.assertIn("exec nginx -g 'daemon off;'", self.entrypoint)
        self.assertIn("nginx -g 'daemon off;' &", self.entrypoint)

    def test_gateway_render_path_exports_backup_shadow_upstream(self) -> None:
        self.assertIn(
            'export BACKUP_READ_API_UPSTREAM="${BACKUP_READ_API_UPSTREAM:-$RUST_API_UPSTREAM}"',
            self.entrypoint,
        )
        self.assertIn("${BACKUP_READ_API_UPSTREAM}", self.entrypoint)

    def test_gateway_rendered_config_routes_backup_shadow_lookups_to_backup_upstream(
        self,
    ) -> None:
        for path in (
            "/_internal/backup/job-status/lookup",
            "/_internal/backup/export-history/lookup",
            "/_internal/backup/list/lookup",
        ):
            with self.subTest(path=path):
                pattern = re.compile(
                    rf"location = {re.escape(path)} \{{(?P<body>.*?)\n\s*\}}",
                    re.DOTALL,
                )
                match = pattern.search(self.rendered_gateway_conf)
                self.assertIsNotNone(match, f"missing rendered location for {path}")
                self.assertIn(
                    "proxy_pass http://blackbox-rust-backup-shadow:48080;",
                    match.group("body"),
                )
                self.assertNotIn(
                    "proxy_pass http://blackbox-rust-api:8080;",
                    match.group("body"),
                )

    def test_gateway_rendered_config_keeps_public_api_default_on_python_upstream(self) -> None:
        self.assertIn("location /api/ {", self.rendered_gateway_conf)
        self.assertIn(
            "proxy_pass http://blackbox-api:8000;",
            self.rendered_gateway_conf,
        )

    def test_gateway_rendered_config_routes_backup_public_read_get_family_to_backup_upstream(self) -> None:
        exact_paths = (
            "/api/v1/data/backups",
            "/api/v1/data/exports",
        )
        for path in exact_paths:
            with self.subTest(path=path):
                pattern = re.compile(
                    rf"location = {re.escape(path)} \{{(?P<body>.*?)\n\s*\}}",
                    re.DOTALL,
                )
                match = pattern.search(self.rendered_gateway_conf)
                self.assertIsNotNone(match, f"missing rendered location for {path}")
                self.assertIn(
                    "proxy_pass http://blackbox-rust-backup-shadow:48080;",
                    match.group("body"),
                )
                self.assertNotIn(
                    "proxy_pass http://blackbox-api:8000;",
                    match.group("body"),
                )

        job_pattern = re.compile(
            r"location ~ \^/api/v1/data/jobs/\[0-9A-Fa-f-\]\+\$ \{(?P<body>.*?)\n\s*\}",
            re.DOTALL,
        )
        job_match = job_pattern.search(self.rendered_gateway_conf)
        self.assertIsNotNone(job_match, "missing rendered backup job-status hybrid location")
        self.assertIn(
            "proxy_pass http://blackbox-rust-backup-shadow:48080;",
            job_match.group("body"),
        )
        self.assertNotIn(
            "proxy_pass http://blackbox-api:8000;",
            job_match.group("body"),
        )

    def test_gateway_rendered_config_routes_public_auth_to_auth_upstream_only(self) -> None:
        pattern = re.compile(
            r"location \^~ /api/v1/auth/ \{(?P<body>.*?)\n\s*\}",
            re.DOTALL,
        )
        match = pattern.search(self.rendered_gateway_conf)
        self.assertIsNotNone(match, "missing rendered auth hybrid location")
        self.assertIn(
            "proxy_pass http://blackbox-rust-api:8080;",
            match.group("body"),
        )
        self.assertNotIn(
            "proxy_pass http://blackbox-api:8000;",
            match.group("body"),
        )

    def test_gateway_rendered_config_keeps_other_candidate_lanes_on_primary_rust_upstream(
        self,
    ) -> None:
        pattern = re.compile(
            r"location = /_internal/candidate-write/token-usage \{(?P<body>.*?)\n\s*\}",
            re.DOTALL,
        )
        match = pattern.search(self.rendered_gateway_conf)
        self.assertIsNotNone(match, "missing rendered token-usage location")
        self.assertIn(
            "proxy_pass http://blackbox-rust-api:8080;",
            match.group("body"),
        )


if __name__ == "__main__":
    unittest.main()
