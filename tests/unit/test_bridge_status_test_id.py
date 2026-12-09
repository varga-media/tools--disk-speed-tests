"""Regression tests ensuring get_test_status and get_current_test expose test_id."""

from datetime import datetime
from pathlib import Path
import sys
import unittest

BRIDGE_DIR = Path(__file__).resolve().parents[2] / "bridge-server"
if str(BRIDGE_DIR) not in sys.path:
    sys.path.insert(0, str(BRIDGE_DIR))

from bridge_status import BridgeStatusMixin


class _DummyBridge(BridgeStatusMixin):
    def __init__(self, running_tests=None):
        self.running_tests = {} if running_tests is None else running_tests


class TestBridgeStatusTestId(unittest.TestCase):
    def test_get_current_test_includes_test_id_for_active_statuses(self):
        for status in ("starting", "running", "disconnected"):
            with self.subTest(status=status):
                test_id = f"test_{status}_123"
                bridge = _DummyBridge({
                    test_id: {
                        "status": status,
                        "start_time": datetime.now().isoformat(),
                        "diskbench_test_type": "quick_max_speed",
                        "estimated_duration": 60,
                    }
                })
                res = bridge.get_current_test()
                self.assertTrue(res["success"])
                self.assertTrue(res["test_running"])
                self.assertEqual(res["test_info"].get("test_id"), test_id)
                self.assertEqual(res["test_info"]["status"], status)

    def test_get_test_status_includes_test_id_without_mutating_stored_state(self):
        stored = {
            "status": "running",
            "start_time": datetime.now().isoformat(),
            "diskbench_test_type": "quick_max_speed",
            "estimated_duration": 60,
        }
        bridge = _DummyBridge({"test_abc": stored})
        res = bridge.get_test_status("test_abc")
        self.assertTrue(res["success"])
        self.assertEqual(res["test_info"].get("test_id"), "test_abc")
        self.assertEqual(res["test_info"]["estimated_duration"], 60)
        self.assertNotIn("test_id", stored)

    def test_get_current_test_and_status_backward_compatibility(self):
        bridge = _DummyBridge({
            "test_done": {"status": "completed", "diskbench_test_type": "quick_max_speed"}
        })
        self.assertEqual(
            bridge.get_current_test(),
            {"success": True, "test_running": False},
        )
        self.assertEqual(
            bridge.get_test_status("missing"),
            {"success": False, "error": "Test not found"},
        )
        self.assertEqual(
            bridge.get_test_status(None),
            {"success": False, "error": "Test not found"},
        )


if __name__ == "__main__":
    unittest.main()
