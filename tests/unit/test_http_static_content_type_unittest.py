import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
BRIDGE_DIR = REPO_ROOT / "bridge-server"
if str(BRIDGE_DIR) not in sys.path:
    sys.path.insert(0, str(BRIDGE_DIR))

from http_handlers import BridgeRequestHandler


class StaticContentTypeTests(unittest.TestCase):
    def test_valid_extension_with_uppercase_suffix_uses_mime_type(self):
        with tempfile.TemporaryDirectory() as root:
            web_gui = Path(root) / "web-gui"
            web_gui.mkdir()
            (web_gui / "theme.CSS").write_text("body {}", encoding="utf-8")
            (web_gui / "theme.css").write_text("a {}", encoding="utf-8")
            import http_handlers
            original_file = http_handlers.__file__
            http_handlers.__file__ = str(Path(root) / "bridge" / "http_handlers.py")
            try:
                handler = BridgeRequestHandler.__new__(BridgeRequestHandler)
                handler._recorded_status = None
                handler._recorded_headers = []
                import io
                handler.wfile = io.BytesIO()
                handler.send_response = lambda code, message=None: setattr(handler, "_recorded_status", code)
                handler.send_header = lambda key, value: handler._recorded_headers.append((key, value))
                handler.end_headers = lambda: None
                handler._send_cors_headers = lambda: None
                handler._serve_static_file("/web-gui/theme.CSS")
                self.assertEqual(handler._recorded_status, 200)
                self.assertIn(("Content-Type", "text/css"), handler._recorded_headers)
                self.assertEqual(handler.wfile.getvalue(), b"body {}")
                handler._recorded_headers.clear()
                handler.wfile = io.BytesIO()
                handler._serve_static_file("/web-gui/theme.css")
            finally:
                http_handlers.__file__ = original_file

            self.assertEqual(handler._recorded_status, 200)
            self.assertIn(("Content-Type", "text/css"), handler._recorded_headers)
            self.assertEqual(handler.wfile.getvalue(), b"a {}")


if __name__ == "__main__":
    unittest.main()
