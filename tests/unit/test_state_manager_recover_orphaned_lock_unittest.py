"""Regression test for SQLite self-lock in StateManager.recover_orphaned_tests()."""

import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from diskbench.core.state_manager import StateManager


class TestRecoverOrphanedTestsLock(unittest.TestCase):
    """Ensure recovering multiple orphaned tests does not deadlock SQLite."""

    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self._tmpdir.name, "state.db")
        self.sm = StateManager(self.db_path)

    def tearDown(self):
        self._tmpdir.cleanup()

    def _age_all_runs(self):
        with self.sm._db() as conn:
            conn.execute(
                "UPDATE test_runs SET started_at = datetime('now', '-2 hours')"
            )

    def test_recover_multiple_orphaned_tests_marks_all_failed_without_lock(self):
        """Multiple orphaned tests must all be updated to 'failed' without SQLite lock."""
        self.assertTrue(
            self.sm.save_test_start(
                "orphan-dead-pid",
                {
                    "diskbench_test_type": "quick_max_mix",
                    "params": {"disk_path": "/tmp", "size_gb": 1},
                    "pid": 999999,
                },
            )
        )
        self.assertTrue(
            self.sm.save_test_start(
                "orphan-no-pid",
                {
                    "diskbench_test_type": "quick_max_mix",
                    "params": {"disk_path": "/tmp", "size_gb": 1},
                },
            )
        )
        self._age_all_runs()

        real_connect = sqlite3.connect

        def fast_timeout_connect(*args, **kwargs):
            kwargs["timeout"] = 0.05
            return real_connect(*args, **kwargs)

        with patch("diskbench.core.state_manager.sqlite3.connect", side_effect=fast_timeout_connect), \
             patch.object(self.sm, "_process_exists", return_value=False):
            orphaned = self.sm.recover_orphaned_tests()

        self.assertEqual(len(orphaned), 2)
        self.assertTrue(all(item["recoverable"] is False for item in orphaned))
        # Both orphaned runs must have been transitioned out of 'running'
        self.assertEqual(self.sm.get_running_tests(), [])

    def test_recover_orphaned_tests_keeps_live_pid_and_handles_empty(self):
        """Valid backward-compatibility paths: empty DB and live-PID orphaned test."""
        self.assertEqual(self.sm.recover_orphaned_tests(), [])

        self.assertTrue(
            self.sm.save_test_start(
                "orphan-live-pid",
                {
                    "diskbench_test_type": "quick_max_mix",
                    "params": {"disk_path": "/tmp", "size_gb": 1},
                    "pid": os.getpid(),
                },
            )
        )
        self._age_all_runs()

        orphaned = self.sm.recover_orphaned_tests()
        self.assertEqual(len(orphaned), 1)
        self.assertEqual(orphaned[0]["id"], "orphan-live-pid")
        self.assertTrue(orphaned[0]["recoverable"])
        self.assertEqual(len(self.sm.get_running_tests()), 1)


if __name__ == "__main__":
    unittest.main()
