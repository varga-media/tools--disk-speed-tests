"""Hardening tests for bridge-server/test_control.py.

Covers:
- Preventing os.killpg from signaling invalid PIDs, self PID, or the bridge server's own PGID
- Handling ProcessLookupError from os.getpgid() when tracked process already exited
- Stopping tests stuck in 'starting' state in stop_all_tests() to prevent start_test deadlock
- Cleaning up output_file and running_tests state if background thread.start() fails
- Rejecting non-dict test_params, non-string test_type, and non-string test_id cleanly
- Sanitizing unexpected exceptions in stop_test() and stop_all_tests()
"""

import os
import sys
import threading
from pathlib import Path

import pytest

BRIDGE_DIR = Path(__file__).resolve().parents[2] / "bridge-server"
if str(BRIDGE_DIR) not in sys.path:
    sys.path.insert(0, str(BRIDGE_DIR))

import server as bridge
import test_control


class DummyProc:
    def __init__(self, pid):
        self.pid = pid

    def poll(self):
        return None


def _make_bridge(monkeypatch):
    b = bridge.DiskBenchBridge()
    b.running_tests.clear()
    b.running_processes.clear()
    monkeypatch.setattr(b, "_verify_fio", lambda: {"path": "/usr/bin/fio", "version": "3.40"})
    monkeypatch.setattr(test_control.time, "sleep", lambda _s: None)
    return b


@pytest.mark.parametrize("bad_pid", [0, -1, None, True, "SELF_PID"])
def test_stop_test_refuses_unsafe_or_self_pid_without_calling_killpg(monkeypatch, bad_pid):
    b = _make_bridge(monkeypatch)
    pid = os.getpid() if bad_pid == "SELF_PID" else bad_pid
    b.running_tests["t_unsafe"] = {"status": "running", "start_time": "2026-01-01T00:00:00"}
    b.running_processes["t_unsafe"] = DummyProc(pid=pid)

    killpg_calls = []
    monkeypatch.setattr(os, "getpgid", lambda p: p if isinstance(p, int) else (_ for _ in ()).throw(TypeError("bad pid")))
    monkeypatch.setattr(os, "killpg", lambda pgid, sig: killpg_calls.append((pgid, sig)))
    monkeypatch.setattr(b, "cleanup_fio_processes", lambda tid=None: [])

    res = b.stop_test("t_unsafe")
    assert res["success"] is True
    assert killpg_calls == []
    assert "t_unsafe" not in b.running_processes
    assert b.running_tests["t_unsafe"]["status"] == "stopped"


def test_stop_test_refuses_to_signal_bridge_own_process_group(monkeypatch):
    b = _make_bridge(monkeypatch)
    own_pgid = os.getpgrp()
    b.running_tests["t_pgid"] = {"status": "running", "start_time": "2026-01-01T00:00:00"}
    b.running_processes["t_pgid"] = DummyProc(pid=own_pgid + 12345)

    killpg_calls = []
    monkeypatch.setattr(os, "getpgid", lambda _p: own_pgid)
    monkeypatch.setattr(os, "killpg", lambda pgid, sig: killpg_calls.append((pgid, sig)))
    monkeypatch.setattr(b, "cleanup_fio_processes", lambda tid=None: [])

    res = b.stop_test("t_pgid")
    assert res["success"] is True
    assert killpg_calls == []
    assert "t_pgid" not in b.running_processes
    assert b.running_tests["t_pgid"]["status"] == "stopped"


def test_stop_test_handles_already_exited_process_in_getpgid(monkeypatch):
    b = _make_bridge(monkeypatch)
    b.running_tests["t_gone"] = {"status": "running", "start_time": "2026-01-01T00:00:00"}
    b.running_processes["t_gone"] = DummyProc(pid=987654)

    def raise_gone(_p):
        raise ProcessLookupError("No such process")

    monkeypatch.setattr(os, "getpgid", raise_gone)
    monkeypatch.setattr(b, "cleanup_fio_processes", lambda tid=None: [])

    res = b.stop_test("t_gone")
    assert res["success"] is True
    assert "t_gone" not in b.running_processes
    assert b.running_tests["t_gone"]["status"] == "stopped"


def test_stop_all_tests_stops_tests_in_starting_state(monkeypatch):
    b = _make_bridge(monkeypatch)
    b.running_tests["t_starting"] = {"status": "starting", "start_time": "2026-01-01T00:00:00"}
    monkeypatch.setattr(b, "cleanup_fio_processes", lambda tid=None: [])

    res = b.stop_all_tests()
    assert res["success"] is True
    assert "t_starting" in res["stopped_tests"]
    assert b.running_tests["t_starting"]["status"] == "stopped"


def test_start_test_rolls_back_state_and_temp_file_when_thread_start_fails(monkeypatch, tmp_path):
    b = _make_bridge(monkeypatch)
    monkeypatch.setattr(bridge, "validate_disk_path", lambda p: True)
    monkeypatch.setattr(bridge, "is_system_path", lambda p: False)
    monkeypatch.setattr(bridge, "check_available_space", lambda p, s: True)

    created_files = []
    orig_mkstemp = test_control.tempfile.mkstemp

    def tracking_mkstemp(**kw):
        fd, path = orig_mkstemp(**kw)
        created_files.append(path)
        return fd, path

    class FailingThread:
        def __init__(self, target=None, args=()):
            self.daemon = False

        def start(self):
            raise RuntimeError("can't start new thread")

    monkeypatch.setattr(test_control.tempfile, "mkstemp", tracking_mkstemp)
    monkeypatch.setattr(threading, "Thread", FailingThread)

    res = b.start_test({"test_type": "quick_max_speed", "disk_path": str(tmp_path), "size_gb": 1})
    assert res["success"] is False
    assert b.running_tests == {}
    assert len(created_files) == 1
    assert not os.path.exists(created_files[0])


@pytest.mark.parametrize("bad_params", [None, [], "bad"])
def test_start_test_rejects_non_dict_params_clearly(monkeypatch, bad_params):
    b = _make_bridge(monkeypatch)
    res = b.start_test(bad_params)
    assert res["success"] is False
    assert "dictionary" in res["error"]


@pytest.mark.parametrize("bad_type", [["quick_max_speed"], {"name": "quick"}, 123, "unknown_preset"])
def test_start_test_rejects_invalid_or_unknown_test_type_without_internal_typeerror(monkeypatch, tmp_path, bad_type):
    b = _make_bridge(monkeypatch)
    monkeypatch.setattr(bridge, "validate_disk_path", lambda p: True)
    monkeypatch.setattr(bridge, "is_system_path", lambda p: False)
    monkeypatch.setattr(bridge, "check_available_space", lambda p, s: True)

    res = b.start_test({"test_type": bad_type, "disk_path": str(tmp_path), "size_gb": 1})
    assert res["success"] is False
    assert "Unknown test id" in res["error"]


@pytest.mark.parametrize("bad_id", [["t1"], {"id": "t1"}])
def test_stop_test_rejects_unhashable_test_id(monkeypatch, bad_id):
    b = _make_bridge(monkeypatch)
    res = b.stop_test(bad_id)
    assert res["success"] is False
    assert res["error"] == "Test not found"


def test_stop_test_and_stop_all_tests_sanitize_unexpected_errors(monkeypatch):
    b = _make_bridge(monkeypatch)
    b.running_tests["t_err"] = {"status": "running", "start_time": "2026-01-01T00:00:00"}

    def boom(*_a, **_kw):
        raise RuntimeError("/private/secret/internal/path failed")

    monkeypatch.setattr(b, "cleanup_fio_processes", boom)

    res_single = b.stop_test("t_err")
    assert res_single["success"] is False
    assert "/private/secret" not in res_single["error"]
    assert "RuntimeError" in res_single["error"]

    b.running_tests.clear()
    res_all = b.stop_all_tests()
    assert res_all["success"] is False
    assert "/private/secret" not in res_all["error"]
    assert "RuntimeError" in res_all["error"]
