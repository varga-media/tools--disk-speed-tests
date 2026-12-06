"""Regression coverage for malformed HTTP Content-Length headers."""
import io
import sys
import unittest
from email.message import Message
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
BRIDGE_DIR = REPO_ROOT / "bridge-server"
if str(BRIDGE_DIR) not in sys.path:
    sys.path.insert(0, str(BRIDGE_DIR))

from http_handlers import BridgeRequestHandler


class _Reader:
    def __init__(self, payload=b"{}"):
        self.called = False
        self.payload = payload

    def read(self, size=-1):
        self.called = True
        return self.payload


class _Bridge:
    def start_test(self, data):
        return {"success": True, "received": data}


class ContentLengthRegressionTest(unittest.TestCase):
    def test_unconvertibly_long_content_length_is_bad_request(self):
        handler = BridgeRequestHandler.__new__(BridgeRequestHandler)
        handler.path = "/api/test/start"
        handler.bridge = _Bridge()
        handler.headers = Message()
        handler.headers["Content-Length"] = "9" * 5000
        handler.rfile = _Reader()
        handler.wfile = io.BytesIO()
        handler.status = None
        handler.send_response = lambda status, message=None: setattr(handler, "status", status)
        handler.send_header = lambda key, value: None
        handler.end_headers = lambda: None

        handler.do_POST()

        self.assertEqual(handler.status, 400)
        self.assertFalse(handler.rfile.called)
        self.assertIn(b"Invalid Content-Length", handler.wfile.getvalue())

    def test_valid_content_length_still_dispatches_start_request(self):
        handler = BridgeRequestHandler.__new__(BridgeRequestHandler)
        handler.path = "/api/test/start"
        handler.bridge = _Bridge()
        handler.headers = Message()
        handler.headers["Content-Length"] = "2"
        handler.rfile = _Reader()
        handler.wfile = io.BytesIO()
        handler.status = None
        handler.send_response = lambda status, message=None: setattr(handler, "status", status)
        handler.send_header = lambda key, value: None
        handler.end_headers = lambda: None

        handler.do_POST()

        self.assertEqual(handler.status, 200)
        self.assertTrue(handler.rfile.called)
        self.assertIn(b'"received": {}', handler.wfile.getvalue())


if __name__ == "__main__":
    unittest.main()
