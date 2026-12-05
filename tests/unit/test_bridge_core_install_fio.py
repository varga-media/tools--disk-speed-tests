"""Regression test for install_fio() forwarding log_callback as keyword arg to execute_diskbench_command()."""

import subprocess
import sys
from pathlib import Path

BRIDGE_DIR = Path(__file__).resolve().parents[2] / "bridge-server"
if str(BRIDGE_DIR) not in sys.path:
    sys.path.insert(0, str(BRIDGE_DIR))

import server as bridge


def test_install_fio_forwards_log_callback_without_triggering_estimated_duration_type_error(monkeypatch):
    b = bridge.DiskBenchBridge()
    recorded_cmds = []

    def fake_run(cmd, cwd=None, capture_output=True, text=True, timeout=None, env=None):
        recorded_cmds.append(cmd)
        return subprocess.CompletedProcess(
            args=cmd,
            returncode=0,
            stdout='{"success": true, "message": "FIO installed"}',
            stderr="",
        )

    monkeypatch.setattr(subprocess, "run", fake_run)

    res = b.install_fio()

    assert res.get("success") is True, res
    assert res.get("message") == "FIO installed"
    assert len(recorded_cmds) == 1
    assert recorded_cmds[0][1:] == ["main.py", "--install", "--json"]
    assert isinstance(res.get("logs"), list) and len(res["logs"]) > 0
    assert any("--install --json" in entry["message"] for entry in res["logs"])


def test_install_fio_happy_path_propagates_command_failure_dict(monkeypatch):
    b = bridge.DiskBenchBridge()

    def fake_run(cmd, cwd=None, capture_output=True, text=True, timeout=None, env=None):
        return subprocess.CompletedProcess(
            args=cmd,
            returncode=1,
            stdout="",
            stderr="brew install failed",
        )

    monkeypatch.setattr(subprocess, "run", fake_run)

    res = b.install_fio()

    assert res.get("success") is False
    assert res.get("error") == "brew install failed"
    assert isinstance(res.get("logs"), list) and len(res["logs"]) > 0
