"""Timezone-aware start times are valid ISO-8601 timestamps."""

from datetime import datetime, timezone
import sys
from pathlib import Path
import unittest

BRIDGE_DIR = Path(__file__).resolve().parents[2] / "bridge-server"
if str(BRIDGE_DIR) not in sys.path:
    sys.path.insert(0, str(BRIDGE_DIR))

from bridge_status import BridgeStatusMixin


class _Bridge(BridgeStatusMixin):
    def __init__(self, start_time):
        self.running_tests = {"t1": {"status": "running", "start_time": start_time}}


class TestTimezoneAwareStartTime(unittest.TestCase):
    def test_timezone_aware_iso_timestamp_reports_running_status(self):
        started = datetime.now(timezone.utc).isoformat()
        result = _Bridge(started).get_test_status("t1")
        self.assertTrue(result["success"])
        self.assertGreaterEqual(result["test_info"]["elapsed_time"], 0)

    def test_timezone_naive_iso_timestamp_remains_supported(self):
        started = datetime.now().isoformat()
        result = _Bridge(started).get_test_status("t1")
        self.assertTrue(result["success"])
        self.assertGreaterEqual(result["test_info"]["elapsed_time"], 0)

    def test_missing_or_invalid_timestamp_still_reports_zero_elapsed(self):
        for started in (None, "not-a-timestamp"):
            with self.subTest(started=started):
                result = _Bridge(started).get_test_status("t1")
                self.assertTrue(result["success"])
                self.assertEqual(result["test_info"]["elapsed_time"], 0.0)


if __name__ == "__main__":
    unittest.main()
