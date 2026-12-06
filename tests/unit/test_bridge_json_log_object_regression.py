import json
from pathlib import Path
import sys
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
BRIDGE_DIR = REPO_ROOT / "bridge-server"
if str(BRIDGE_DIR) not in sys.path:
    sys.path.insert(0, str(BRIDGE_DIR))

from server import DiskBenchBridge


class JsonLogObjectRegressionTest(unittest.TestCase):
    def test_extract_json_ignores_json_formatted_log_before_result(self):
        bridge = DiskBenchBridge.__new__(DiskBenchBridge)
        mixed = '{"level":"info","message":"starting"}\n{"success":true,"value":42}\n'

        extracted = bridge._extract_json_from_output(mixed)

        self.assertEqual(json.loads(extracted), {"success": True, "value": 42})


if __name__ == "__main__":
    unittest.main()
