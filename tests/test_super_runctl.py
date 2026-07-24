from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import textwrap
import unittest
from unittest import mock


PROJECT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_DIR))

from credential_store import Credentials  # noqa: E402
import super_runctl  # noqa: E402


FAKE_RUNNER = r'''
import json
import signal
import sys
import time

stopping = False

def request_stop(_signum, _frame):
    global stopping
    stopping = True

for signal_name in ("SIGINT", "SIGTERM", "SIGBREAK"):
    if hasattr(signal, signal_name):
        signal.signal(getattr(signal, signal_name), request_stop)

credentials = json.loads(sys.stdin.readline())
print(json.dumps({
    "event": "fake_runner_started",
    "email": credentials["email"],
    "password_received": bool(credentials["password"]),
}), flush=True)
credentials = {}
while not stopping:
    time.sleep(0.05)
print(json.dumps({"event": "fake_runner_stopped"}), flush=True)
'''


class BackgroundControlTests(unittest.TestCase):
    def test_encrypt_and_decrypt_cli_masks_password_by_default(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            credential_path = Path(temporary_directory) / "credentials.enc"
            master_key = "long-test-master-passphrase"
            password = "brain-account-password"
            output = io.StringIO()
            with (
                mock.patch.dict(os.environ, {super_runctl.MASTER_KEY_ENV: master_key}),
                mock.patch("builtins.input", return_value="runner@example.com"),
                mock.patch("getpass.getpass", return_value=password),
                contextlib.redirect_stdout(output),
            ):
                result = super_runctl.main(
                    ["--encrypt", "--credential-file", str(credential_path)]
                )
            self.assertEqual(0, result)
            encrypted = credential_path.read_text(encoding="utf-8")
            self.assertNotIn(password, encrypted)
            self.assertNotIn("runner@example.com", encrypted)

            output = io.StringIO()
            with (
                mock.patch.dict(os.environ, {super_runctl.MASTER_KEY_ENV: master_key}),
                contextlib.redirect_stdout(output),
            ):
                result = super_runctl.main(
                    ["--decrypt", "--credential-file", str(credential_path)]
                )
            self.assertEqual(0, result)
            decrypted_summary = output.getvalue()
            self.assertIn("runner@example.com", decrypted_summary)
            self.assertNotIn(password, decrypted_summary)

            output = io.StringIO()
            with (
                mock.patch.dict(os.environ, {super_runctl.MASTER_KEY_ENV: master_key}),
                contextlib.redirect_stdout(output),
            ):
                result = super_runctl.main(
                    [
                        "--decrypt",
                        "--show-password",
                        "--credential-file",
                        str(credential_path),
                    ]
                )
            self.assertEqual(0, result)
            self.assertIn(password, output.getvalue())

    def test_start_status_stop_and_secret_free_log(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            temporary_path = Path(temporary_directory)
            runner_path = temporary_path / "fake_runner.py"
            runner_path.write_text(
                textwrap.dedent(FAKE_RUNNER),
                encoding="utf-8",
                newline="\n",
            )
            runtime_dir = temporary_path / "runtime"
            secret = "must-not-appear-in-log"

            running = super_runctl.start_background(
                Credentials("runner@example.com", secret),
                runtime_dir=runtime_dir,
                runner_command=[sys.executable, str(runner_path)],
                log_max_bytes=1024 * 1024,
                log_backups=1,
                startup_timeout=10,
            )
            self.assertEqual("running", running["status"])
            self.assertTrue(running["runner_pid"] > 0)

            status = super_runctl.background_status(runtime_dir)
            self.assertEqual("running", status["status"])
            self.assertTrue(status["process_alive"])

            stopped = super_runctl.end_background(
                runtime_dir=runtime_dir,
                timeout=10,
            )
            self.assertEqual("stopped", stopped["status"])

            serialized_state = (runtime_dir / "state.json").read_text(
                encoding="utf-8"
            )
            self.assertNotIn(secret, serialized_state)

            log = (runtime_dir / "super-run.log").read_text(encoding="utf-8")
            self.assertIn("fake_runner_started", log)
            self.assertIn("fake_runner_stopped", log)
            self.assertNotIn(secret, log)


if __name__ == "__main__":
    unittest.main()
