"""Canonical test IDs retain their configured fallback duration in status views."""

import sys
import unittest
from pathlib import Path

BRIDGE_DIR = Path(__file__).resolve().parents[2] / "bridge-server"
if str(BRIDGE_DIR) not in sys.path:
    sys.path.insert(0, str(BRIDGE_DIR))

from bridge_status import BridgeStatusMixin


class _DummyBridge(BridgeStatusMixin):
    def __init__(self):
        self.running_tests = {}


class CanonicalDurationFallbackTests(unittest.TestCase):
    def test_canonical_prores_ids_use_show_duration_when_saved_estimate_is_missing(self):
        for test_type in ("prores_422_real", "prores_422_hq_real"):
            with self.subTest(test_type=test_type):
                bridge = _DummyBridge()
                bridge.running_tests["test-prores"] = {
                    "status": "running",
                    "start_time": "2026-12-06T12:00:00",
                    "diskbench_test_type": test_type,
                }

                result = bridge.get_test_status("test-prores")

                self.assertEqual(result["test_info"]["estimated_duration"], 9300)

    def test_existing_fallbacks_and_custom_duration_remain_unchanged(self):
        self.assertEqual(BridgeStatusMixin._estimate_duration("qlab_prores_422_show"), 9300)
        self.assertEqual(BridgeStatusMixin._estimate_duration("thermal_maximum"), 5400)
        self.assertEqual(BridgeStatusMixin._estimate_duration("quick_max_speed"), 60)

        bridge = _DummyBridge()
        bridge.running_tests["custom"] = {
            "status": "running",
            "start_time": "2026-12-06T12:00:00",
            "diskbench_test_type": "custom",
            "estimated_duration": 600,
        }
        result = bridge.get_test_status("custom")
        self.assertEqual(result["test_info"]["estimated_duration"], 600)


if __name__ == "__main__":
    unittest.main()
