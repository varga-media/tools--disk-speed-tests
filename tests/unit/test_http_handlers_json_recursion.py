"""Regression tests for deeply nested JSON payloads in bridge-server/http_handlers.py."""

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


class _RecordingBridge:
    def __init__(self):
        self.calls = []

    def start_test(self, data):
        self.calls.append(("start_test", data))
        return {"success": True, "test_id": "t1"}

    def install_fio(self):
        self.calls.append(("install_fio",))
        return {"success": True}

    def validate_setup(self):
        self.calls.append(("validate_setup",))
        return {"success": True}


def _make_handler(path, body, bridge=None):
    handler = BridgeRequestHandler.__new__(BridgeRequestHandler)
    handler.bridge = bridge if bridge is not None else _RecordingBridge()
    handler.path = path
    msg = Message()
    msg["Content-Length"] = str(len(body))
    handler.headers = msg
    handler.rfile = io.BytesIO(body)
    handler.wfile = io.BytesIO()
    handler._recorded_status = None

    def _send_response(code, message=None):
        handler._recorded_status = code

    handler.send_response = _send_response
    handler.send_header = lambda k, v: None
    handler.end_headers = lambda: None
    return handler


def _response_json(handler):
    return json.loads(handler.wfile.getvalue().decode("utf-8"))


class TestHttpHandlersJsonRecursion(unittest.TestCase):
    def test_post_deeply_nested_json_returns_400_instead_of_500(self):
        depth = 100_000
        body = (b"[" * depth) + (b"]" * depth)
        for path in ("/api/test/start", "/api/setup", "/api/validate"):
            with self.subTest(path=path):
                bridge = _RecordingBridge()
                handler = _make_handler(path=path, body=body, bridge=bridge)
                handler.do_POST()
                self.assertEqual(handler._recorded_status, 400)
                self.assertEqual(
                    _response_json(handler),
                    {"success": False, "error": "Invalid JSON data"},
                )
                self.assertEqual(bridge.calls, [])

    def test_post_valid_payloads_remain_backward_compatible(self):
        bridge = _RecordingBridge()

        start_handler = _make_handler(
            path="/api/test/start",
            body=json.dumps({"disk_path": "/tmp", "test_type": "quick_max_speed"}).encode("utf-8"),
            bridge=bridge,
        )
        start_handler.do_POST()
        self.assertEqual(start_handler._recorded_status, 200)
        self.assertTrue(_response_json(start_handler)["success"])

        setup_handler = _make_handler(
            path="/api/setup",
            body=json.dumps({"action": "install_fio"}).encode("utf-8"),
            bridge=bridge,
        )
        setup_handler.do_POST()
        self.assertEqual(setup_handler._recorded_status, 200)
        self.assertTrue(_response_json(setup_handler)["success"])

        self.assertEqual(
            bridge.calls,
            [
                ("start_test", {"disk_path": "/tmp", "test_type": "quick_max_speed"}),
                ("install_fio",),
            ],
        )


if __name__ == "__main__":
    unittest.main()
