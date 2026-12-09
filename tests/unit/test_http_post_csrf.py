"""CSRF guard for bridge POST endpoints (audit P2-4)."""

import io
import json
import sys
from email.message import Message
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
BRIDGE_DIR = REPO_ROOT / "bridge-server"
if str(BRIDGE_DIR) not in sys.path:
    sys.path.insert(0, str(BRIDGE_DIR))

from http_handlers import BridgeRequestHandler  # noqa: E402


class _RecordingBridge:
    def __init__(self):
        self.calls = []

    def start_test(self, data):
        self.calls.append(("start_test", data))
        return {"success": True}

    def stop_all_tests(self):
        self.calls.append(("stop_all_tests",))
        return {"success": True}


def _post(path, body=b"", headers=None):
    bridge = _RecordingBridge()
    handler = BridgeRequestHandler.__new__(BridgeRequestHandler)
    handler.bridge = bridge
    handler.path = path
    msg = Message()
    msg["Content-Length"] = str(len(body))
    for key, value in (headers or {}).items():
        msg[key] = value
    handler.headers = msg
    handler.rfile = io.BytesIO(body)
    handler.wfile = io.BytesIO()
    handler._recorded_status = None
    handler.send_response = lambda code, message=None: setattr(handler, "_recorded_status", code)
    handler.send_header = lambda key, value: None
    handler.end_headers = lambda: None
    handler.do_POST()
    return handler, bridge


_START_BODY = json.dumps({"disk_path": "/tmp", "test_type": "quick_max_speed"}).encode()


@pytest.mark.parametrize("origin", ["https://evil.example", "null", "http://localhost.evil.example"])
@pytest.mark.parametrize("path", ["/api/test/start", "/api/test/stop-all"])
def test_post_rejects_foreign_origin_with_403(origin, path):
    handler, bridge = _post(
        path, _START_BODY, {"Origin": origin, "Content-Type": "application/json"}
    )
    assert handler._recorded_status == 403
    assert bridge.calls == []


@pytest.mark.parametrize(
    "content_type",
    ["text/plain", "text/plain;charset=UTF-8", "application/x-www-form-urlencoded", "multipart/form-data"],
)
def test_post_rejects_simple_request_content_types_with_415(content_type):
    handler, bridge = _post(
        "/api/test/start", _START_BODY,
        {"Origin": "http://localhost:8765", "Content-Type": content_type},
    )
    assert handler._recorded_status == 415
    assert bridge.calls == []


@pytest.mark.parametrize(
    "headers",
    [
        {"Origin": "http://localhost:8765", "Content-Type": "application/json"},
        {"Origin": "http://127.0.0.1:8765", "Content-Type": "application/json; charset=utf-8"},
        {},  # non-browser local client (curl/CLI) without Origin
    ],
)
def test_post_accepts_local_gui_and_headerless_clients(headers):
    handler, bridge = _post("/api/test/start", _START_BODY, headers)
    assert handler._recorded_status == 200
    assert json.loads(handler.wfile.getvalue())["success"] is True
    assert bridge.calls and bridge.calls[0][0] == "start_test"
