"""Regression test for custom_params={'duration': None} in bridge-server/test_control.py."""

import os
import sys
from pathlib import Path

BRIDGE_DIR = Path(__file__).resolve().parents[2] / "bridge-server"
if str(BRIDGE_DIR) not in sys.path:
    sys.path.insert(0, str(BRIDGE_DIR))

import server as bridge
import test_control


class _DummyThread:
    def __init__(self, target=None, args=(), daemon=None):
        self.target = target
        self.args = args
        self.daemon = daemon
        self.started = False

    def start(self):
        self.started = True


def _setup_bridge(monkeypatch):
    b = bridge.DiskBenchBridge()
    b.running_tests.clear()
    b.running_processes.clear()
    monkeypatch.setattr(b, "_verify_fio", lambda: {"path": "/usr/bin/fio", "version": "3.40"})
    monkeypatch.setattr(bridge, "validate_disk_path", lambda _p: True)
    monkeypatch.setattr(bridge, "is_system_path", lambda _p: False)
    monkeypatch.setattr(bridge, "check_available_space", lambda _p, _s: True)
    monkeypatch.setattr(test_control.threading, "Thread", _DummyThread)
    return b


def test_start_test_custom_params_with_explicit_none_duration_defaults_to_60(monkeypatch, tmp_path):
    b = _setup_bridge(monkeypatch)
    created_configs = []
    orig_generate = b._generate_custom_fio_config

    def tracking_generate(params):
        path = orig_generate(params)
        created_configs.append(path)
        return path

    monkeypatch.setattr(b, "_generate_custom_fio_config", tracking_generate)

    try:
        res = b.start_test(
            {
                "disk_path": str(tmp_path),
                "size_gb": 1,
                "test_type": "custom",
                "custom_params": {"duration": None},
            }
        )

        assert res.get("success") is True, res
        tid = res["test_id"]
        assert b.running_tests[tid]["estimated_duration"] == 60
        assert len(created_configs) == 1
        assert os.path.exists(created_configs[0])
    finally:
        for tid, info in list(b.running_tests.items()):
            out = info.get("output_file")
            if out and os.path.exists(out):
                os.unlink(out)
        for cfg in created_configs:
            if os.path.exists(cfg):
                os.unlink(cfg)


def test_start_test_custom_params_happy_path_explicit_duration(monkeypatch, tmp_path):
    b = _setup_bridge(monkeypatch)
    created_configs = []
    orig_generate = b._generate_custom_fio_config

    def tracking_generate(params):
        path = orig_generate(params)
        created_configs.append(path)
        return path

    monkeypatch.setattr(b, "_generate_custom_fio_config", tracking_generate)

    try:
        res = b.start_test(
            {
                "disk_path": str(tmp_path),
                "size_gb": 1,
                "test_type": "custom",
                "custom_params": {"duration": 90, "block_size": "1M", "rw_mix": 50},
            }
        )

        assert res.get("success") is True, res
        tid = res["test_id"]
        assert b.running_tests[tid]["estimated_duration"] == 90
    finally:
        for tid, info in list(b.running_tests.items()):
            out = info.get("output_file")
            if out and os.path.exists(out):
                os.unlink(out)
        for cfg in created_configs:
            if os.path.exists(cfg):
                os.unlink(cfg)
