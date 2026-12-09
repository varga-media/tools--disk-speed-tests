"""Regression tests for temp-file cleanup in DiskBenchBridgeCore._save_persistent_state."""

import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
BRIDGE_CORE_PATH = ROOT / "bridge-server" / "bridge_core.py"


def _load_bridge_core():
    spec = importlib.util.spec_from_file_location("bridge_core_save_cleanup_under_test", BRIDGE_CORE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _make_bridge(state_file: Path):
    mod = _load_bridge_core()
    bridge = mod.DiskBenchBridgeCore.__new__(mod.DiskBenchBridgeCore)
    bridge.running_tests = {}
    bridge.running_processes = {}
    bridge.logger = mod.logging.getLogger("test_bridge_core_save_state_cleanup")
    bridge.state_file = str(state_file)
    return mod, bridge


class TestSavePersistentStateTempCleanup(unittest.TestCase):
    def test_removes_temp_file_when_replace_fails(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            state_dir = Path(tmp_dir) / "state_as_dir"
            state_dir.mkdir()

            _, bridge = _make_bridge(state_dir)
            bridge.running_tests = {"t1": {"status": "running"}}
            bridge._save_persistent_state()

            leftover = list(Path(tmp_dir).glob(".bridge_state_*.tmp"))
            self.assertEqual(leftover, [])

    def test_ignores_oserror_when_temp_file_already_missing(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            state_file = Path(tmp_dir) / "state.json"
            mod, bridge = _make_bridge(state_file)
            bridge.running_tests = {"t1": {"status": "running"}}

            with mock.patch.object(mod.os, "replace", side_effect=OSError("replace failed")), \
                 mock.patch.object(mod.os, "unlink", side_effect=FileNotFoundError("already gone")):
                bridge._save_persistent_state()

            self.assertFalse(state_file.exists())

    def test_valid_save_persists_state_and_leaves_no_temp_files(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            state_file = Path(tmp_dir) / "state.json"
            _, bridge = _make_bridge(state_file)
            bridge.running_tests = {"t1": {"status": "completed"}}
            bridge._save_persistent_state()

            self.assertTrue(state_file.is_file())
            saved = json.loads(state_file.read_text(encoding="utf-8"))
            self.assertEqual(saved["running_tests"], {"t1": {"status": "completed"}})
            self.assertEqual(list(Path(tmp_dir).glob(".bridge_state_*.tmp")), [])


if __name__ == "__main__":
    unittest.main()
