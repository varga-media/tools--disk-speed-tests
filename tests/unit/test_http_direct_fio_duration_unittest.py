import io
import json
import sys
import unittest
from email.message import Message
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
BRIDGE_DIR = REPO_ROOT / "bridge-server"
if str(BRIDGE_DIR) not in sys.path:
    sys.path.insert(0, str(BRIDGE_DIR))

from http_handlers import BridgeRequestHandler


class RecordingBridge:
    def __init__(self):
        self.calls = []

    def run_direct_fio_test(self, params):
        self.calls.append(params)
        return {"success": True}


def make_handler(path, bridge):
    handler = BridgeRequestHandler.__new__(BridgeRequestHandler)
    handler.bridge = bridge
    handler.path = path
    handler.headers = Message()
    handler.wfile = io.BytesIO()
    handler._recorded_status = None
    handler._recorded_headers = []
    handler.send_response = lambda status, message=None: setattr(handler, "_recorded_status", status)
    handler.send_header = lambda key, value: handler._recorded_headers.append((key, value))
    handler.end_headers = lambda: None
    return handler


class DirectFioDurationTests(unittest.TestCase):
    def test_malformed_duration_is_rejected_without_running_default_test(self):
        bridge = RecordingBridge()
        handler = make_handler("/api/test-direct-fio?duration=oops", bridge)

        handler._handle_direct_fio_test()

        self.assertEqual(handler._recorded_status, 400)
        self.assertEqual(json.loads(handler.wfile.getvalue())["error"], "Invalid duration parameter")
        self.assertEqual(bridge.calls, [])

    def test_valid_duration_is_forwarded_unchanged(self):
        bridge = RecordingBridge()
        handler = make_handler("/api/test-direct-fio?duration=30", bridge)

        handler._handle_direct_fio_test()

        self.assertEqual(handler._recorded_status, 200)
        self.assertEqual(bridge.calls, [{"duration": 30}])

    def test_absent_duration_keeps_default_parameter_behavior(self):
        bridge = RecordingBridge()
        handler = make_handler("/api/test-direct-fio", bridge)

        handler._handle_direct_fio_test()

        self.assertEqual(handler._recorded_status, 200)
        self.assertEqual(bridge.calls, [{}])


if __name__ == "__main__":
    unittest.main()
