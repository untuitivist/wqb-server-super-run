from __future__ import annotations

import contextlib
import io
import json
import random
import sys
import unittest
from pathlib import Path
from unittest import mock


PROJECT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_DIR))

import super_run  # noqa: E402


class BatchBuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        random.seed(20260724)
        cls.catalog = super_run.load_settings()

    def test_full_batch_is_valid_and_json_serializable(self) -> None:
        config = super_run.BuildConfig()
        original_positive_count = len(self.catalog.selections["POSITIVE"])

        payloads = super_run.build_batch(self.catalog, config)

        self.assertEqual(100, len(payloads))
        self.assertTrue(all(payload["type"] == "SUPER" for payload in payloads))
        self.assertTrue(all(payload["settings"]["selectionHandling"] == "POSITIVE" for payload in payloads))
        self.assertEqual(original_positive_count, len(self.catalog.selections["POSITIVE"]))
        json.dumps(payloads, ensure_ascii=False, allow_nan=False)

    def test_small_batch_uses_requested_size(self) -> None:
        config = super_run.BuildConfig(
            batch_size=7,
            condition_pool_size=20,
            score_pool_size=10,
        )
        payloads = super_run.build_batch(self.catalog, config)
        self.assertEqual(7, len(payloads))

    def test_batch_size_cannot_exceed_unique_pairs(self) -> None:
        config = super_run.BuildConfig(
            batch_size=5,
            condition_pool_size=2,
            score_pool_size=2,
        )
        with self.assertRaisesRegex(ValueError, "unique condition-score pairs"):
            super_run.build_batch(self.catalog, config)

    def test_credentials_can_be_read_from_anonymous_pipe(self) -> None:
        payload = json.dumps(
            {"email": "runner@example.com", "password": "pipe-secret"}
        )
        with mock.patch.object(sys, "stdin", io.StringIO(payload + "\n")):
            credentials = super_run._load_credentials(
                PROJECT_DIR / ".env",
                credentials_stdin=True,
            )
        self.assertEqual(("runner@example.com", "pipe-secret"), credentials)

    def test_live_orchestration_with_fake_session(self) -> None:
        class FakeResponse:
            ok = True

        class FakeSession:
            def __init__(self) -> None:
                self.closed = False
                self.submitted = 0

            async def concurrent_simulate(self, payloads, concurrency, **kwargs):
                self.submitted = len(payloads)
                self.concurrency = concurrency
                self.kwargs = kwargs
                return [FakeResponse() for _ in payloads]

            def close(self) -> None:
                self.closed = True

        session = FakeSession()
        config = super_run.BuildConfig(
            batch_size=3,
            condition_pool_size=20,
            score_pool_size=10,
        )
        with (
            mock.patch.object(super_run, "_authenticate", return_value=session),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            result = super_run.run_live(
                self.catalog,
                config,
                concurrency=1,
                max_batches=1,
                batch_interval=0,
                auth_timeout=1,
                env_file=PROJECT_DIR / ".env",
                seed=20260724,
            )

        self.assertEqual(0, result)
        self.assertEqual(3, session.submitted)
        self.assertEqual(1, session.concurrency)
        self.assertEqual({"return_exceptions": True, "log": None}, session.kwargs)
        self.assertTrue(session.closed)


if __name__ == "__main__":
    unittest.main()
