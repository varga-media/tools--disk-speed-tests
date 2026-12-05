"""Hardening tests for bridge-server/process_manager.py.

Covers:
- Rejecting non-positive, boolean, and non-integer PIDs in _pid_alive()
- Blocking process-group (0, -pgid), broadcast (-1), boolean, non-int, and self PIDs in _kill_pid()
- Blocking unsafe/self PIDs in _kill_tracked_process() while evicting stale entries
- Excluding self, non-positive, duplicate, and non-fio commands in _find_orphan_fio_pids()
- Validating args (type, string elements, NUL bytes) and estimated_duration in execute_diskbench_command()
"""
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

BRIDGE_DIR = Path(__file__).resolve().parents[2] / "bridge-server"
if str(BRIDGE_DIR) not in sys.path:
    sys.path.insert(0, str(BRIDGE_DIR))

import process_manager
import server as bridge


class FakePopen:
    def __init__(self, pid):
        self.pid = pid

    def poll(self):
        return None


def _make_bridge() -> bridge.DiskBenchBridge:
    b = bridge.DiskBenchBridge()
    b.running_processes.clear()
    b.running_tests.clear()
    return b


def _make_safe_kill_recorder(calls):
    def fake_kill(pid, sig):
        calls.append((pid, sig))
        if not isinstance(pid, int):
            raise TypeError(f"an integer is required (got type {type(pid).__name__})")
        return None

    return fake_kill


# ---- _pid_alive PID validation ----

@pytest.mark.parametrize("bad_pid", [0, -1, -1234, True, False, None, "123"])
def test_pid_alive_rejects_unsafe_pids(monkeypatch, bad_pid):
    kill_calls = []
    monkeypatch.setattr(os, "kill", _make_safe_kill_recorder(kill_calls))

    assert bridge.DiskBenchBridge._pid_alive(bad_pid) is False
    assert kill_calls == []


# ---- _kill_pid PID validation & self-protection ----

@pytest.mark.parametrize("bad_pid", [0, -1, -42, True, None, "SELF"])
def test_kill_pid_rejects_unsafe_and_self_pids(monkeypatch, bad_pid):
    b = _make_bridge()
    target_pid = os.getpid() if bad_pid == "SELF" else bad_pid

    kill_calls = []
    monkeypatch.setattr(os, "kill", _make_safe_kill_recorder(kill_calls))
    monkeypatch.setattr(process_manager.time, "sleep", lambda _s: None)

    killed = b._kill_pid(target_pid, label="hardening-test")
    assert killed == []
    assert kill_calls == []


# ---- _kill_tracked_process validation & cleanup ----

@pytest.mark.parametrize("bad_pid", [0, -1, None, "SELF"])
def test_kill_tracked_process_rejects_unsafe_pid_and_evicts_entry(monkeypatch, bad_pid):
    b = _make_bridge()
    target_pid = os.getpid() if bad_pid == "SELF" else bad_pid
    proc = FakePopen(pid=target_pid)
    b.running_processes["bad_test"] = proc

    kill_calls = []
    monkeypatch.setattr(os, "kill", _make_safe_kill_recorder(kill_calls))
    monkeypatch.setattr(process_manager.time, "sleep", lambda _s: None)

    killed = b._kill_tracked_process("bad_test", proc)
    assert killed == []
    assert kill_calls == []
    assert "bad_test" not in b.running_processes


# ---- _find_orphan_fio_pids hardening ----

def test_find_orphan_fio_pids_excludes_self_and_non_positive_pids(monkeypatch):
    b = _make_bridge()
    my_pid = os.getpid()
    ps_output = (
        f"user  {my_pid}  0.0  0.1 12345 6789 ? Sl 12:00 0:01 /usr/bin/fio --filename=/tmp/diskbench-test_self\n"
        "user  0      0.0  0.1 12345 6789 ? Sl 12:00 0:01 /usr/bin/fio --filename=/tmp/diskbench-test_zero\n"
        "user  -5     0.0  0.1 12345 6789 ? Sl 12:00 0:01 /usr/bin/fio --filename=/tmp/diskbench-test_neg\n"
        "user  7777   0.0  0.1 12345 6789 ? Sl 12:00 0:01 /usr/bin/fio --filename=/tmp/diskbench-test_ok\n"
    )
    fake_result = MagicMock(returncode=0, stdout=ps_output)
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: fake_result)

    orphans = b._find_orphan_fio_pids()
    assert orphans == [7777]


def test_find_orphan_fio_pids_ignores_non_fio_commands_and_username_markers(monkeypatch):
    b = _make_bridge()
    ps_output = (
        "user            4001  0.0  0.1 12345 6789 ? S  12:00 0:00 python3 /opt/bridge/server.py --fio diskbench_1\n"
        "user            4002  0.0  0.1 12345 6789 ? S  12:00 0:00 grep fio /tmp/diskbench-test_2\n"
        "diskbench_user  4003  0.0  0.1 12345 6789 ? S  12:00 0:00 /usr/bin/fio --filename=/var/data/other\n"
        "user            4004  0.0  0.1 12345 6789 ? Sl 12:00 0:01 /usr/bin/fio-noshm --filename=/tmp/diskbench-test_4\n"
        "user            4005  0.0  0.1 12345 6789 ? Sl 12:00 0:01 /usr/bin/fio /tmp/diskbench-test_5/fio_config.ini\n"
        "user            4005  0.0  0.1 12345 6789 ? Sl 12:00 0:01 /usr/bin/fio /tmp/diskbench-test_5/fio_config.ini\n"
    )
    fake_result = MagicMock(returncode=0, stdout=ps_output)
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: fake_result)

    orphans = b._find_orphan_fio_pids()
    assert orphans == [4004, 4005]


# ---- execute_diskbench_command input validation ----

@pytest.mark.parametrize("bad_args", [None, "--version", ["--version", 123], ["--path", "/tmp/a\x00b"]])
def test_execute_diskbench_command_rejects_invalid_args_without_spawning(monkeypatch, bad_args):
    b = _make_bridge()
    spawned = []

    def fake_run(cmd, **kw):
        spawned.append(cmd)
        return MagicMock(returncode=0, stdout='{"success": true}', stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)

    res = b.execute_diskbench_command(bad_args)
    assert res["success"] is False
    assert "Invalid command arguments" in res["error"]
    assert spawned == []


@pytest.mark.parametrize("bad_duration", [True, -5, "60"])
def test_execute_diskbench_command_rejects_invalid_estimated_duration(monkeypatch, bad_duration):
    b = _make_bridge()
    spawned = []

    def fake_run(cmd, **kw):
        spawned.append(cmd)
        return MagicMock(returncode=0, stdout='{"success": true}', stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)

    res = b.execute_diskbench_command(["--version"], estimated_duration=bad_duration)
    assert res["success"] is False
    assert "estimated_duration" in res["error"]
    assert spawned == []
