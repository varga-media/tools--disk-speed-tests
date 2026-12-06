import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

BRIDGE_DIR = Path(__file__).resolve().parents[2] / "bridge-server"
sys.path.insert(0, str(BRIDGE_DIR))
from test_control import TestControlMixin


class StopAllCorruptStateTest(unittest.TestCase):
    def _bridge(self, running_tests):
        return SimpleNamespace(
            running_tests=running_tests,
            logger=SimpleNamespace(info=lambda *_: None, error=lambda *_: None),
            cleanup_fio_processes=lambda: [1234],
        )

    def test_corrupt_state_does_not_prevent_orphan_cleanup(self):
        result = TestControlMixin.stop_all_tests(self._bridge({"corrupt": None}))
        self.assertTrue(result["success"])
        self.assertEqual(result["killed_pids"], [1234])

    def test_valid_running_state_still_uses_normal_stop_path(self):
        bridge = self._bridge({"valid": {"status": "running"}})
        bridge.stop_test = lambda test_id: {"success": True, "killed_pids": []}
        result = TestControlMixin.stop_all_tests(bridge)
        self.assertTrue(result["success"])
        self.assertEqual(result["stopped_tests"], ["valid"])


if __name__ == "__main__":
    unittest.main()
