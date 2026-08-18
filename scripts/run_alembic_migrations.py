#!/usr/bin/env python3
from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys
from typing import Mapping

from dotenv import dotenv_values
from sqlalchemy.engine import make_url


REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"


def resolve_database_url(values: Mapping[str, str]) -> str:
    raw_url = values.get("DATABASE_URL")
    if not raw_url:
        raise ValueError("DATABASE_URL is required for migrations")

    url = make_url(raw_url)
    if url.host != "postgres":
        return url.render_as_string(hide_password=False)

    raw_port = values.get("POSTGRES_PORT") or "5432"
    try:
        port = int(raw_port)
    except ValueError as exc:
        raise ValueError(f"POSTGRES_PORT must be an integer, got {raw_port!r}") from exc

    return url.set(host="127.0.0.1", port=port).render_as_string(hide_password=False)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run BlackBox Alembic migrations")
    parser.add_argument("--env-file", default=".env", help="deployment env file")
    args = parser.parse_args()

    env_path = Path(args.env_file)
    if not env_path.is_absolute():
        env_path = REPO_ROOT / env_path
    if not env_path.is_file():
        parser.error(f"env file does not exist: {env_path}")

    file_values = {
        key: value
        for key, value in dotenv_values(env_path).items()
        if value is not None
    }
    environment = {**file_values, **os.environ}
    environment["DATABASE_URL"] = resolve_database_url(environment)

    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND_DIR,
        env=environment,
        check=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
