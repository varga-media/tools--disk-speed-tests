"""Regression test for malformed persisted state in background cleanup."""

import sys
import unittest
from pathlib import Path

BRIDGE_DIR = Path(__file__).resolve().parents[2] / "bridge-server"
if str(BRIDGE_DIR) not in sys.path:
    sys.path.insert(0, str(BRIDGE_DIR))

from bridge_status import BridgeStatusMixin


class _DummyBridge(BridgeStatusMixin):
    def __init__(self, running_tests):
        self.running_tests = running_tests
        self.saved = False

    def cleanup_fio_processes(self, test_id=None):
        return []

    def _save_persistent_state(self):
        self.saved = True


class CleanupCorruptStateTest(unittest.TestCase):
    def test_cleanup_all_background_tests_does_not_sweep_active_tests(self):
        class TrackingBridge(_DummyBridge):
            def __init__(self):
                super().__init__({
                    "background": {"status": "disconnected"},
                    "active": {"status": "running"},
                })
                self.cleanup_calls = []

            def cleanup_fio_processes(self, test_id=None):
                self.cleanup_calls.append(test_id)
                return [4321] if test_id == "background" else []

        bridge = TrackingBridge()
        result = bridge.cleanup_all_background_tests()

        self.assertTrue(result["success"])
        self.assertEqual(result["cleaned_tests"], ["background"])
        self.assertEqual(result["killed_pids"], [4321])
        self.assertIn("and 1 FIO processes", result["message"])
        self.assertEqual(bridge.cleanup_calls, ["background"])
        self.assertIn("active", bridge.running_tests)

    def test_non_dict_state_is_reported_as_corrupt_without_attribute_error(self):
        for state in ("corrupted", None):
            with self.subTest(state=state):
                bridge = _DummyBridge({"t1": state})
                self.assertEqual(
                    bridge.cleanup_background_test("t1"),
                    {"success": False, "error": "Corrupted test state"},
                )
                self.assertIn("t1", bridge.running_tests)

    def test_valid_disconnected_state_still_cleans_up(self):
        bridge = _DummyBridge({"t1": {"status": "disconnected"}})
        result = bridge.cleanup_background_test("t1")
        self.assertTrue(result["success"])
        self.assertNotIn("t1", bridge.running_tests)
        self.assertTrue(bridge.saved)


if __name__ == "__main__":
    unittest.main()
