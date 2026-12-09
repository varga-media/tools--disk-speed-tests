"""Regression tests for corrupted test state handling in TestControlMixin.stop_test."""

import importlib.util
import logging
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
BRIDGE_DIR = ROOT / "bridge-server"
TEST_CONTROL_PATH = BRIDGE_DIR / "test_control.py"


def _load_test_control_class():
    bridge_dir_str = str(BRIDGE_DIR)
    added = False
    if bridge_dir_str not in sys.path:
        sys.path.insert(0, bridge_dir_str)
        added = True
    try:
        spec = importlib.util.spec_from_file_location(
            "test_control_under_test", TEST_CONTROL_PATH
        )
        module = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(module)
        return module.TestControlMixin
    finally:
        if added and bridge_dir_str in sys.path:
            sys.path.remove(bridge_dir_str)


class _DummyBridge:
    def __init__(self, mixin_cls):
        self.running_tests = {}
        self.running_processes = {}
        self.logger = logging.getLogger("test_stop_test_corrupted_state")
        self._stop_test = mixin_cls.stop_test.__get__(self, _DummyBridge)

    def cleanup_fio_processes(self, test_id=None):
        return []

    def stop_test(self, test_id):
        return self._stop_test(test_id)


class TestStopTestCorruptedState(unittest.TestCase):
    def setUp(self):
        self.mixin_cls = _load_test_control_class()
        self.bridge = _DummyBridge(self.mixin_cls)

    def test_stop_test_returns_corrupted_state_error_for_non_dict_entry(self):
        for bad_state in (None, "not-a-dict", ["running"], 42):
            with self.subTest(bad_state=bad_state):
                self.bridge.running_tests["t_bad"] = bad_state
                result = self.bridge.stop_test("t_bad")
                self.assertEqual(
                    result,
                    {"success": False, "error": "Corrupted test state"},
                )

    def test_stop_test_valid_paths_preserved(self):
        self.assertEqual(
            self.bridge.stop_test("missing"),
            {"success": False, "error": "Test not found"},
        )
        self.assertEqual(
            self.bridge.stop_test(None),
            {"success": False, "error": "Test not found"},
        )

        self.bridge.running_tests["t_done"] = {"status": "completed"}
        self.assertEqual(
            self.bridge.stop_test("t_done"),
            {"success": False, "error": "Test is not running (status: completed)"},
        )

        self.bridge.running_tests["t_run"] = {"status": "running"}
        result = self.bridge.stop_test("t_run")
        self.assertTrue(result["success"])
        self.assertEqual(self.bridge.running_tests["t_run"]["status"], "stopped")
        self.assertEqual(result["killed_pids"], [])


if __name__ == "__main__":
    unittest.main()
