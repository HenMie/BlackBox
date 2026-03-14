import subprocess
import tempfile
import time
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = REPO_ROOT / "scripts/lib/dev-mac-common.sh"
HTTP_SERVER_CMD = ["python3", "-m", "http.server", "0"]


class DevMacCommonProcessOwnershipTests(unittest.TestCase):
    def start_http_server(self, cwd: Path) -> subprocess.Popen[str]:
        process = subprocess.Popen(
            HTTP_SERVER_CMD,
            cwd=cwd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            text=True,
        )
        time.sleep(1)
        return process

    def shell_process_belongs_to_repo(self, pid: int) -> bool:
        command = (
            f"source '{SCRIPT_PATH}'; "
            f"process_belongs_to_repo {pid} \"$(ps -p {pid} -o command=)\""
        )
        result = subprocess.run(
            ["bash", "-lc", command],
            cwd=REPO_ROOT,
            check=False,
        )
        return result.returncode == 0

    def test_repo_owned_process_can_be_detected_by_cwd(self) -> None:
        with tempfile.TemporaryDirectory(dir=REPO_ROOT) as temp_dir:
            process = self.start_http_server(Path(temp_dir))
            try:
                self.assertTrue(self.shell_process_belongs_to_repo(process.pid))
            finally:
                process.terminate()
                process.wait(timeout=5)

    def test_external_process_is_not_treated_as_repo_owned(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            process = self.start_http_server(Path(temp_dir))
            try:
                self.assertFalse(self.shell_process_belongs_to_repo(process.pid))
            finally:
                process.terminate()
                process.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()
