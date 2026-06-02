from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts/run_backend_rust_restore_exact_route_rollback_event.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "run_backend_rust_restore_exact_route_rollback_event",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_render_nginx_template_substitutes_only_braced_env_vars():
    module = _load_module()

    rendered, names = module.render_nginx_template(
        "proxy_pass http://${RUST_API_UPSTREAM};\nproxy_set_header Host $host;\n",
        {"RUST_API_UPSTREAM": "blackbox-rust-api:8080"},
    )

    assert names == ["RUST_API_UPSTREAM"]
    assert "proxy_pass http://blackbox-rust-api:8080;" in rendered
    assert "proxy_set_header Host $host;" in rendered


def test_build_rollback_config_moves_only_restore_route_to_python():
    module = _load_module()
    config = """
http {
  server {
    location = /api/v1/data/restore {
      proxy_pass http://blackbox-rust-api:8080;
      proxy_set_header Host $host;
    }

    location /api/ {
      proxy_pass http://blackbox-api:8000;
      proxy_set_header Host $host;
    }
  }
}
"""

    rollback_config, blocks = module.build_rollback_config(
        config,
        rust_upstream="blackbox-rust-api:8080",
        default_upstream="blackbox-api:8000",
    )

    assert "proxy_pass http://blackbox-api:8000;" in blocks["rollback_restore_block"]
    assert "proxy_pass http://blackbox-rust-api:8080;" not in blocks["rollback_restore_block"]
    assert "location /api/" in blocks["broad_api_block"]
    assert rollback_config.count("proxy_pass http://blackbox-api:8000;") == 2


def test_build_rollback_config_rejects_non_rust_source_restore_route():
    module = _load_module()
    config = """
http {
  server {
    location = /api/v1/data/restore {
      proxy_pass http://blackbox-api:8000;
    }
    location /api/ {
      proxy_pass http://blackbox-api:8000;
    }
  }
}
"""

    try:
        module.build_rollback_config(
            config,
            rust_upstream="blackbox-rust-api:8080",
            default_upstream="blackbox-api:8000",
        )
    except ValueError as exc:
        assert "source restore location is not routed to Rust" in str(exc)
    else:  # pragma: no cover - assertion clarity
        raise AssertionError("expected ValueError")
