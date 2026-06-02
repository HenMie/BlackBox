#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_NGINX_TEMPLATE = REPO_ROOT / "nginx.conf"
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/restore-trigger-local-rollback-event-current/summary.json"
DEFAULT_CONTAINER = "blackbox-rust-drill-blackbox-gateway-1"

NON_CLAIMS = [
    "It does not prove public restore trigger enqueue routing.",
    "It does not prove broad /api restore routing.",
    "It does not prove rollback after Rust restore effects.",
    "It does not prove restore runtime handoff.",
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove Python retirement.",
]


@dataclass(frozen=True)
class CommandResult:
    args: list[str]
    returncode: int
    stdout: str
    stderr: str


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _now_compact() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _display(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path.resolve())


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def run_command(args: list[str], *, input_text: str | None = None) -> CommandResult:
    completed = subprocess.run(
        args,
        input=input_text,
        text=True,
        capture_output=True,
        check=False,
    )
    return CommandResult(
        args=args,
        returncode=completed.returncode,
        stdout=completed.stdout,
        stderr=completed.stderr,
    )


def _require_success(result: CommandResult) -> None:
    if result.returncode != 0:
        raise RuntimeError(
            f"command failed ({result.returncode}): {' '.join(result.args)}\n"
            f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        )


def docker_env(container: str) -> dict[str, str]:
    result = run_command(["docker", "exec", container, "env"])
    _require_success(result)
    env: dict[str, str] = {}
    for line in result.stdout.splitlines():
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        env[key] = value
    return env


def render_nginx_template(template: str, env: dict[str, str]) -> tuple[str, list[str]]:
    required = sorted(set(re.findall(r"\$\{([A-Z0-9_]+)\}", template)))
    missing = [name for name in required if name not in env]
    if missing:
        raise ValueError(f"missing required gateway env vars: {', '.join(missing)}")
    rendered = template
    for name in required:
        rendered = rendered.replace("${" + name + "}", env[name])
    return rendered, required


def location_block(config: str, location_line: str) -> str:
    lines = config.splitlines()
    for start, line in enumerate(lines):
        if line.strip() != location_line:
            continue
        depth = 0
        block: list[str] = []
        for current in lines[start:]:
            block.append(current)
            depth += current.count("{") - current.count("}")
            if depth == 0:
                return "\n".join(block)
    raise ValueError(f"missing location block: {location_line}")


def replace_location_block(config: str, old_block: str, new_block: str) -> str:
    if config.count(old_block) != 1:
        raise ValueError("expected exactly one matching location block")
    return config.replace(old_block, new_block, 1)


def build_rollback_config(
    rendered_config: str,
    *,
    rust_upstream: str,
    default_upstream: str,
) -> tuple[str, dict[str, str]]:
    restore_line = "location = /api/v1/data/restore {"
    api_line = "location /api/ {"
    restore_block = location_block(rendered_config, restore_line)
    broad_api_block = location_block(rendered_config, api_line)
    rust_proxy = f"proxy_pass http://{rust_upstream};"
    default_proxy = f"proxy_pass http://{default_upstream};"
    if rust_proxy not in restore_block:
        raise ValueError("source restore location is not routed to Rust upstream")
    if default_proxy not in broad_api_block:
        raise ValueError("broad /api fallback is not routed to default Python upstream")
    rollback_restore_block = restore_block.replace(rust_proxy, default_proxy, 1)
    rollback_config = replace_location_block(
        rendered_config,
        restore_block,
        rollback_restore_block,
    )
    return rollback_config, {
        "source_restore_block": restore_block,
        "rollback_restore_block": rollback_restore_block,
        "broad_api_block": broad_api_block,
    }


def _copy_text_to_container(container: str, text: str, target: str) -> CommandResult:
    return run_command(["docker", "exec", "-i", container, "sh", "-c", f"cat > {target}"], input_text=text)


def _container_read(container: str, path: str) -> str:
    result = run_command(["docker", "exec", container, "cat", path])
    _require_success(result)
    return result.stdout


def _container_write(container: str, path: str, text: str) -> CommandResult:
    return _copy_text_to_container(container, text, path)


def _container_test_nginx(container: str, config_path: str) -> CommandResult:
    return run_command(["docker", "exec", container, "nginx", "-t", "-c", config_path])


def _container_reload_nginx(container: str) -> CommandResult:
    return run_command(["docker", "exec", container, "nginx", "-s", "reload"])


def _container_nginx_dump(container: str) -> CommandResult:
    return run_command(["docker", "exec", container, "nginx", "-T"])


def perform_rollback_event(
    *,
    container: str,
    nginx_template_path: Path,
    output_path: Path,
    apply_live: bool,
) -> dict[str, Any]:
    generated_at = _now_utc()
    rollback_event_id = f"restore-exact-route-local-rollback-{_now_compact()}"
    env = docker_env(container)
    template = nginx_template_path.read_text()
    rendered, rendered_env_vars = render_nginx_template(template, env)
    rust_upstream = env.get("RUST_API_UPSTREAM", "")
    default_upstream = env.get("DEFAULT_API_UPSTREAM", "")
    rollback_config, blocks = build_rollback_config(
        rendered,
        rust_upstream=rust_upstream,
        default_upstream=default_upstream,
    )

    temp_prefix = f"/tmp/{rollback_event_id}"
    rendered_path = f"{temp_prefix}.rendered-rust.conf"
    rollback_path = f"{temp_prefix}.rollback-python.conf"
    original_config = ""
    rendered_test = CommandResult([], 1, "", "not run")
    rollback_test = CommandResult([], 1, "", "not run")
    current_reload = CommandResult([], 1, "", "not run")
    rollback_reload = CommandResult([], 1, "", "not run")
    restore_reload = CommandResult([], 1, "", "not run")
    current_dump = CommandResult([], 1, "", "not run")
    rollback_dump = CommandResult([], 1, "", "not run")
    restored_original = False

    try:
        original_config = _container_read(container, "/etc/nginx/nginx.conf")
        _require_success(_container_write(container, rendered_path, rendered))
        _require_success(_container_write(container, rollback_path, rollback_config))
        rendered_test = _container_test_nginx(container, rendered_path)
        _require_success(rendered_test)
        rollback_test = _container_test_nginx(container, rollback_path)
        _require_success(rollback_test)
        if apply_live:
            _require_success(_container_write(container, "/etc/nginx/nginx.conf", rendered))
            current_reload = _container_reload_nginx(container)
            _require_success(current_reload)
            current_dump = _container_nginx_dump(container)
            _require_success(current_dump)
            _require_success(_container_write(container, "/etc/nginx/nginx.conf", rollback_config))
            rollback_reload = _container_reload_nginx(container)
            _require_success(rollback_reload)
            rollback_dump = _container_nginx_dump(container)
            _require_success(rollback_dump)
    finally:
        if apply_live and original_config:
            restore_result = _container_write(container, "/etc/nginx/nginx.conf", original_config)
            if restore_result.returncode == 0:
                restore_test = _container_test_nginx(container, "/etc/nginx/nginx.conf")
                if restore_test.returncode == 0:
                    restore_reload = _container_reload_nginx(container)
                    restored_original = restore_reload.returncode == 0

    rollback_restore_block = blocks["rollback_restore_block"]
    broad_api_block = blocks["broad_api_block"]
    source_restore_block = blocks["source_restore_block"]
    default_proxy = f"proxy_pass http://{default_upstream};"
    rust_proxy = f"proxy_pass http://{rust_upstream};"
    stop_line = {
        "source_restore_route_rust_ready": rust_proxy in source_restore_block,
        "rollback_restore_route_python_ready": default_proxy in rollback_restore_block
        and rust_proxy not in rollback_restore_block,
        "broad_api_default_python_ready": default_proxy in broad_api_block,
        "rendered_current_config_syntax_ready": rendered_test.returncode == 0,
        "rollback_config_syntax_ready": rollback_test.returncode == 0,
        "rendered_current_config_live_reload_ready": (not apply_live) or current_reload.returncode == 0,
        "rollback_config_live_reload_ready": (not apply_live) or rollback_reload.returncode == 0,
        "original_gateway_config_restored": (not apply_live) or restored_original,
    }
    stop_line["restore_exact_route_local_rollback_event_ready"] = all(stop_line.values())
    summary = {
        "generated_at": generated_at,
        "packet_kind": "restore_exact_route_local_rollback_event",
        "rollback_event_id": rollback_event_id,
        "gateway_container": container,
        "source_ref": _display(nginx_template_path),
        "rendered_env_vars": rendered_env_vars,
        "upstreams": {
            "rust_api_upstream": rust_upstream,
            "default_api_upstream": default_upstream,
        },
        "config_paths": {
            "container_rendered_current_config": rendered_path,
            "container_rollback_config": rollback_path,
            "container_live_config": "/etc/nginx/nginx.conf" if apply_live else None,
        },
        "stop_line": stop_line,
        "evidence": {
            "source_restore_block": source_restore_block,
            "rollback_restore_block": rollback_restore_block,
            "broad_api_block": broad_api_block,
            "rendered_nginx_test": {
                "returncode": rendered_test.returncode,
                "stdout": rendered_test.stdout,
                "stderr": rendered_test.stderr,
            },
            "rollback_nginx_test": {
                "returncode": rollback_test.returncode,
                "stdout": rollback_test.stdout,
                "stderr": rollback_test.stderr,
            },
            "current_reload": {
                "returncode": current_reload.returncode,
                "stdout": current_reload.stdout,
                "stderr": current_reload.stderr,
            },
            "current_nginx_dump_contains_rust_restore_block": rust_proxy in current_dump.stdout,
            "rollback_reload": {
                "returncode": rollback_reload.returncode,
                "stdout": rollback_reload.stdout,
                "stderr": rollback_reload.stderr,
            },
            "rollback_nginx_dump_contains_python_restore_block": default_proxy in rollback_dump.stdout,
            "restore_original_reload": {
                "returncode": restore_reload.returncode,
                "stdout": restore_reload.stdout,
                "stderr": restore_reload.stderr,
            },
        },
        "non_claims": NON_CLAIMS,
    }
    _write_json(output_path, summary)
    return summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Render current gateway config, temporarily roll exact /api/v1/data/restore "
            "to Python in a scratch gateway container, then restore the original config."
        )
    )
    parser.add_argument("--gateway-container", default=DEFAULT_CONTAINER)
    parser.add_argument("--nginx-template", type=Path, default=DEFAULT_NGINX_TEMPLATE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--no-live-reload",
        action="store_true",
        help="Only render and syntax-test the rollback config; do not install/reload it.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    nginx_template = args.nginx_template if args.nginx_template.is_absolute() else REPO_ROOT / args.nginx_template
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    summary = perform_rollback_event(
        container=args.gateway_container,
        nginx_template_path=nginx_template,
        output_path=output,
        apply_live=not args.no_live_reload,
    )
    print(f"[restore-exact-route-rollback-event] wrote {_display(output)}")
    print(json.dumps(summary["stop_line"], indent=2, ensure_ascii=False))
    return 0 if summary["stop_line"]["restore_exact_route_local_rollback_event_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
