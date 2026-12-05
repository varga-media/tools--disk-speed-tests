"""Security and robustness hardening tests for bridge-server/http_handlers.py."""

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

from http_handlers import BridgeRequestHandler


class _RecordingBridge:
    def __init__(self):
        self.calls = []

    def start_test(self, data):
        self.calls.append(("start_test", data))
        return {"success": True}

    def install_fio(self):
        self.calls.append(("install_fio",))
        return {"success": True}


class _TrackingReader:
    def __init__(self, payload: bytes):
        self._buf = io.BytesIO(payload)
        self.read_called = False

    def read(self, n=-1):
        self.read_called = True
        return self._buf.read(n)


def _make_handler(path="/", headers=None, body=b"", bridge=None):
    handler = BridgeRequestHandler.__new__(BridgeRequestHandler)
    handler.bridge = bridge if bridge is not None else _RecordingBridge()
    handler.path = path
    msg = Message()
    for k, v in (headers or {}).items():
        msg[k] = v
    handler.headers = msg
    handler.rfile = _TrackingReader(body)
    handler.wfile = io.BytesIO()
    handler._recorded_status = None
    handler._recorded_headers = []

    def _send_response(code, message=None):
        handler._recorded_status = code

    def _send_header(key, value):
        handler._recorded_headers.append((key, value))

    def _end_headers():
        return None

    handler.send_response = _send_response
    handler.send_header = _send_header
    handler.end_headers = _end_headers
    return handler


def _response_json(handler):
    return json.loads(handler.wfile.getvalue().decode("utf-8"))


@pytest.mark.parametrize(
    "malicious_origin",
    [
        "http://localhost:80@evil.example",
        "http://localhost:.evil.example",
        "http://127.0.0.1:8080.evil.example",
        "http://localhost:8080/path",
        "http://localhost:99999",
        "http://localhost:8080\r\nX-Evil: 1",
    ],
)
def test_cors_rejects_spoofed_localhost_origins(malicious_origin):
    handler = _make_handler(headers={"Origin": malicious_origin})
    handler._send_cors_headers()
    acao = [v for k, v in handler._recorded_headers if k == "Access-Control-Allow-Origin"]
    assert acao == ["http://localhost"]


def test_post_rejects_oversized_content_length_with_413():
    bridge = _RecordingBridge()
    handler = _make_handler(
        path="/api/test/start",
        headers={"Content-Length": str(2 * 1024 * 1024)},
        body=b"{}",
        bridge=bridge,
    )
    handler.do_POST()
    assert handler._recorded_status == 413
    assert handler.rfile.read_called is False
    assert bridge.calls == []


@pytest.mark.parametrize("bad_length", ["-5", "not-a-number", "+10"])
def test_post_rejects_invalid_or_negative_content_length_with_400(bad_length):
    bridge = _RecordingBridge()
    handler = _make_handler(
        path="/api/test/start",
        headers={"Content-Length": bad_length},
        body=b'{"x":1}',
        bridge=bridge,
    )
    handler.do_POST()
    assert handler._recorded_status == 400
    assert "Content-Length" in _response_json(handler)["error"]
    assert handler.rfile.read_called is False
    assert bridge.calls == []


def test_start_test_rejects_invalid_utf8_with_400():
    bridge = _RecordingBridge()
    handler = _make_handler(path="/api/test/start", bridge=bridge)
    handler._handle_start_test(b"\xff\xfe")
    assert handler._recorded_status == 400
    assert bridge.calls == []


@pytest.mark.parametrize("payload", [b"[1, 2]", b"null", b'"text"'])
def test_start_test_rejects_non_object_json_with_400(payload):
    bridge = _RecordingBridge()
    handler = _make_handler(path="/api/test/start", bridge=bridge)
    handler._handle_start_test(payload)
    assert handler._recorded_status == 400
    assert bridge.calls == []


@pytest.mark.parametrize("payload", [b"\xff\xfe", b"[]", b'{"action": ["list"]}'])
def test_dispatch_post_action_rejects_invalid_payloads_with_400(payload):
    bridge = _RecordingBridge()
    handler = _make_handler(path="/api/setup", bridge=bridge)
    handler._handle_setup_action(payload)
    assert handler._recorded_status == 400
    assert bridge.calls == []


@pytest.mark.parametrize("bad_path", ["/web-gui/", "/web-gui/app.js\x00"])
def test_serve_static_file_rejects_directory_and_nul_byte_with_403(bad_path):
    handler = _make_handler(path=bad_path)
    handler._serve_static_file(bad_path)
    assert handler._recorded_status == 403
