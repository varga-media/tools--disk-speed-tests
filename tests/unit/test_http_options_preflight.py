"""Real HTTP wire tests for BridgeRequestHandler.do_OPTIONS CORS preflight."""

import http.client
import json
import sys
import threading
from contextlib import contextmanager
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
BRIDGE_DIR = REPO_ROOT / "bridge-server"
if str(BRIDGE_DIR) not in sys.path:
    sys.path.insert(0, str(BRIDGE_DIR))

from http_handlers import ThreadedHTTPServer, create_request_handler


class _DummyBridge:
    def detect_system_status(self):
        return {"ok": True}


@contextmanager
def _running_bridge_server():
    server = ThreadedHTTPServer(("127.0.0.1", 0), create_request_handler(_DummyBridge()))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server.server_address
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_options_preflight_returns_valid_204_http_response_with_cors_headers():
    with _running_bridge_server() as (host, port):
        conn = http.client.HTTPConnection(host, port, timeout=5)
        try:
            conn.request(
                "OPTIONS",
                "/api/test/start",
                headers={
                    "Origin": "http://localhost:3000",
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": "Content-Type",
                },
            )
            resp = conn.getresponse()
            body = resp.read()
        finally:
            conn.close()

    assert resp.status == 204
    assert body == b""
    assert resp.getheader("Access-Control-Allow-Origin") == "http://localhost:3000"
    assert resp.getheader("Access-Control-Allow-Methods") == "GET, POST, OPTIONS"
    assert resp.getheader("Access-Control-Allow-Headers") == "Content-Type"
    assert resp.getheader("Vary") == "Origin"


def test_options_preflight_untrusted_origin_returns_valid_204_with_localhost_fallback():
    with _running_bridge_server() as (host, port):
        conn = http.client.HTTPConnection(host, port, timeout=5)
        try:
            conn.request(
                "OPTIONS",
                "/api/test/start",
                headers={"Origin": "https://evil.example"},
            )
            resp = conn.getresponse()
            body = resp.read()
        finally:
            conn.close()

    assert resp.status == 204
    assert body == b""
    assert resp.getheader("Access-Control-Allow-Origin") == "http://localhost"
    assert resp.getheader("Vary") == "Origin"


def test_get_status_returns_valid_200_json_response():
    with _running_bridge_server() as (host, port):
        conn = http.client.HTTPConnection(host, port, timeout=5)
        try:
            conn.request(
                "GET",
                "/api/status",
                headers={"Origin": "http://localhost:3000"},
            )
            resp = conn.getresponse()
            body = resp.read()
        finally:
            conn.close()

    assert resp.status == 200
    assert resp.getheader("Content-Type") == "application/json"
    assert resp.getheader("Access-Control-Allow-Origin") == "http://localhost:3000"
    assert json.loads(body.decode("utf-8")) == {"ok": True}
