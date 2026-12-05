"""Regression tests for accepting canonical QLab TestId strings in bridge start_test."""

import os
import sys
import threading
from pathlib import Path

import pytest

BRIDGE_DIR = Path(__file__).resolve().parents[2] / "bridge-server"
if str(BRIDGE_DIR) not in sys.path:
    sys.path.insert(0, str(BRIDGE_DIR))

import server as bridge


class _RecordingThread:
    launched = []

    def __init__(self, target=None, args=()):
        self.target = target
        self.args = args
        self.daemon = False

    def start(self):
        self.__class__.launched.append(self.args)


def _make_bridge(monkeypatch):
    _RecordingThread.launched = []
    b = bridge.DiskBenchBridge()
    b.running_tests.clear()
    b.running_processes.clear()
    monkeypatch.setattr(b, "_verify_fio", lambda: {"path": "/usr/bin/fio", "version": "3.40"})
    monkeypatch.setattr(bridge, "validate_disk_path", lambda _p: True)
    monkeypatch.setattr(bridge, "is_system_path", lambda _p: False)
    monkeypatch.setattr(bridge, "check_available_space", lambda _p, _s: True)
    monkeypatch.setattr(threading, "Thread", _RecordingThread)
    return b


@pytest.mark.parametrize(
    "canonical_id",
    [
        "quick_max_mix",
        "prores_422_real",
        "prores_422_hq_real",
        "thermal_maximum",
    ],
)
def test_start_test_accepts_canonical_qlab_pattern_ids(monkeypatch, tmp_path, canonical_id):
    b = _make_bridge(monkeypatch)
    res = b.start_test(
        {
            "test_type": canonical_id,
            "disk_path": str(tmp_path),
            "size_gb": 1,
            "show_progress": False,
        }
    )
    try:
        assert res["success"] is True, res
        assert res["diskbench_test_type"] == canonical_id
        assert len(_RecordingThread.launched) == 1
        _tid, cli_args, _est = _RecordingThread.launched[0]
        assert cli_args[:2] == ["--test", canonical_id]
    finally:
        for info in b.running_tests.values():
            out = info.get("output_file")
            if out and os.path.exists(out):
                os.unlink(out)


def test_start_test_keeps_legacy_mapping_happy_path(monkeypatch, tmp_path):
    b = _make_bridge(monkeypatch)
    res = b.start_test(
        {
            "test_type": "quick_max_speed",
            "disk_path": str(tmp_path),
            "size_gb": 1,
            "show_progress": False,
        }
    )
    try:
        assert res["success"] is True, res
        assert res["diskbench_test_type"] == "quick_max_mix"
    finally:
        for info in b.running_tests.values():
            out = info.get("output_file")
            if out and os.path.exists(out):
                os.unlink(out)


def test_start_test_still_rejects_unknown_test_id(monkeypatch, tmp_path):
    b = _make_bridge(monkeypatch)
    res = b.start_test(
        {
            "test_type": "nonexistent_pattern",
            "disk_path": str(tmp_path),
            "size_gb": 1,
        }
    )
    assert res["success"] is False
    assert "Unknown test id 'nonexistent_pattern'" in res["error"]
    assert "'quick_max_mix'" in res["error"]
    assert _RecordingThread.launched == []
