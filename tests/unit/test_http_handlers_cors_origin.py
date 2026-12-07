"""Regression tests for _is_allowed_cors_origin in bridge-server/http_handlers.py."""

import importlib.util
import sys
import unittest
from pathlib import Path

_BRIDGE_DIR = Path(__file__).resolve().parents[2] / "bridge-server"
_HTTP_HANDLERS_PATH = _BRIDGE_DIR / "http_handlers.py"


def _load_http_handlers():
    bridge_str = str(_BRIDGE_DIR)
    added = False
    if bridge_str not in sys.path:
        sys.path.insert(0, bridge_str)
        added = True
    try:
        spec = importlib.util.spec_from_file_location("bridge_http_handlers_cors_test", _HTTP_HANDLERS_PATH)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        if added and bridge_str in sys.path:
            sys.path.remove(bridge_str)


class TestIsAllowedCorsOrigin(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.http_handlers = _load_http_handlers()

    def test_non_string_origin_returns_false(self):
        for bad_origin in (None, 123, b"http://localhost", ["http://localhost"]):
            with self.subTest(origin=bad_origin):
                self.assertFalse(self.http_handlers._is_allowed_cors_origin(bad_origin))

    def test_non_ascii_port_digits_rejected(self):
        self.assertFalse(self.http_handlers._is_allowed_cors_origin("http://localhost:\u0668\u0660\u0668\u0660"))
        self.assertFalse(self.http_handlers._is_allowed_cors_origin("http://127.0.0.1:\uff18\uff10"))

    def test_valid_local_origins_allowed(self):
        for origin in (
            "http://localhost",
            "http://localhost:8080",
            "http://127.0.0.1",
            "http://127.0.0.1:1",
            "http://127.0.0.1:65535",
        ):
            with self.subTest(origin=origin):
                self.assertTrue(self.http_handlers._is_allowed_cors_origin(origin))

    def test_invalid_origins_rejected(self):
        for origin in (
            "",
            "http://localhost:0",
            "http://localhost:65536",
            "http://evil.com",
            "https://localhost:8080",
            "http://localhost:8080\n",
        ):
            with self.subTest(origin=origin):
                self.assertFalse(self.http_handlers._is_allowed_cors_origin(origin))


if __name__ == "__main__":
    unittest.main()
