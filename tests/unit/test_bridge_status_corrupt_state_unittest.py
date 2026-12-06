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
