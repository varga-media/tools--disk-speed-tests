"""Regression tests for optional persisted test parameters."""

import tempfile
import unittest
from pathlib import Path

from diskbench.core.state_manager import StateManager


class StateManagerNoneParamsRegressionTest(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.manager = StateManager(db_path=str(Path(self.temp_dir.name) / "state.db"))

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_save_test_start_accepts_explicit_none_params(self):
        self.assertTrue(self.manager.save_test_start("none-params", {"params": None}))
        saved = self.manager.get_running_tests()[0]
        self.assertEqual(saved["disk_path"], "")
        self.assertEqual(saved["size_gb"], 0)
        self.assertEqual(saved["params"], {})

    def test_save_test_start_preserves_valid_params(self):
        self.assertTrue(self.manager.save_test_start(
            "valid-params", {"params": {"disk_path": "/mnt/data", "size_gb": 2}}
        ))
        saved = self.manager.get_running_tests()[0]
        self.assertEqual(saved["disk_path"], "/mnt/data")
        self.assertEqual(saved["size_gb"], 2)
        self.assertEqual(saved["params"], {"disk_path": "/mnt/data", "size_gb": 2})


if __name__ == "__main__":
    unittest.main()
