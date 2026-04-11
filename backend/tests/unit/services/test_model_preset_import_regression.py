from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


BACKEND_ROOT = Path(__file__).resolve().parents[3]


def test_fresh_interpreter_can_import_model_preset_and_app_main_without_circular_import():
    env = os.environ.copy()
    env.update(
        {
            "DATABASE_URL": "postgresql+asyncpg://test:test@localhost:5432/test_blackbox",
            "REDIS_URL": "redis://localhost:6379/15",
            "SECRET_KEY": "test-secret-key-for-testing-only",
            "ENCRYPTION_KEY": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
            "STORAGE_PATH": "/tmp/blackbox-test-storage",
        }
    )

    completed = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "from app.services.model_preset import canonicalize_stored_preset_type; "
                "import app.main; "
                "print(canonicalize_stored_preset_type.__name__)"
            ),
        ],
        cwd=BACKEND_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    assert completed.stdout.strip() == "canonicalize_stored_preset_type"
