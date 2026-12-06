"""Regression tests for preserving explicitly supplied empty result data."""

import json
import os
import tempfile
import unittest

from diskbench.core.state_manager import StateManager


class StateManagerEmptyResultRegressionTest(unittest.TestCase):
    def setUp(self):
        handle = tempfile.NamedTemporaryFile(delete=False, suffix=".db")
        self.db_path = handle.name
        handle.close()
        self.manager = StateManager(db_path=self.db_path)
        self.manager.save_test_start("empty-result", {"params": {}})

    def tearDown(self):
        os.unlink(self.db_path)

    def test_explicit_empty_result_is_persisted_as_json_object(self):
        self.assertTrue(
            self.manager.update_test_status("empty-result", "completed", result_data={})
        )
        with self.manager._db() as conn:
            raw_result = conn.execute(
                "SELECT result_json FROM test_runs WHERE id = ?", ("empty-result",)
            ).fetchone()["result_json"]

        self.assertEqual(raw_result, "{}")
        self.assertEqual(json.loads(raw_result), {})

    def test_nonempty_and_missing_results_keep_existing_behavior(self):
        self.manager.save_test_start("nonempty-result", {"params": {}})
        self.assertTrue(self.manager.update_test_status(
            "nonempty-result", "completed", result_data={"ok": True}
        ))
        self.manager.save_test_start("missing-result", {"params": {}})
        self.assertTrue(self.manager.update_test_status("missing-result", "completed"))

        with self.manager._db() as conn:
            rows = conn.execute(
                "SELECT id, result_json FROM test_runs WHERE id IN (?, ?)",
                ("nonempty-result", "missing-result"),
            ).fetchall()
        persisted = {row["id"]: row["result_json"] for row in rows}
        self.assertEqual(json.loads(persisted["nonempty-result"]), {"ok": True})
        self.assertIsNone(persisted["missing-result"])


if __name__ == "__main__":
    unittest.main()
