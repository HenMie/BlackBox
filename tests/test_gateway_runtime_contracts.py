import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
NGINX_CONF = REPO_ROOT / "nginx.conf"
DOCKER_ENTRYPOINT = REPO_ROOT / "docker-entrypoint.sh"


class GatewayRuntimeContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.nginx_conf = NGINX_CONF.read_text()
        cls.entrypoint = DOCKER_ENTRYPOINT.read_text()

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


if __name__ == "__main__":
    unittest.main()
