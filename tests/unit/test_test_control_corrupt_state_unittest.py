"""Regression test for malformed persisted state in TestControlMixin.start_test."""

import logging
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

BRIDGE_DIR = Path(__file__).resolve().parents[2] / "bridge-server"
if str(BRIDGE_DIR) not in sys.path:
    sys.path.insert(0, str(BRIDGE_DIR))

from test_control import TestControlMixin


class _DummyControlBridge(TestControlMixin):
    def __init__(self, running_tests):
        self.test_start_lock = threading.Lock()
        self.running_tests = running_tests
        self.running_processes = {}
        self.logger = logging.getLogger("test_control_corrupt_state")
        self.started_threads = []

    def _verify_fio(self):
        return None

    def _run_test_thread(self, test_id, args, estimated_duration):
        self.started_threads.append((test_id, args, estimated_duration))


class _ImmediateThread:
    def __init__(self, target=None, args=(), kwargs=None):
        self.target = target
        self.args = args
        self.kwargs = kwargs or {}
        self.daemon = False

    def start(self):
        if self.target:
            self.target(*self.args, **self.kwargs)


class StartTestCorruptStateTest(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)

    def _cleanup_output_file(self, bridge, test_id):
        info = bridge.running_tests.get(test_id)
        if isinstance(info, dict) and info.get("output_file"):
            try:
                os.unlink(info["output_file"])
            except OSError:
                pass

    def test_start_test_ignores_non_dict_entries_in_running_tests(self):
        for corrupt_entry in (None, "corrupted", 123):
            with self.subTest(corrupt_entry=corrupt_entry):
                bridge = _DummyControlBridge({"stale_corrupt": corrupt_entry})
                with (
                    mock.patch("validation.validate_disk_path", return_value=True),
                    mock.patch("validation.is_system_path", return_value=False),
                    mock.patch("validation.check_available_space", return_value=True),
                    mock.patch("test_control.threading.Thread", _ImmediateThread),
                ):
                    result = bridge.start_test({
                        "disk_path": self.temp_dir.name,
                        "size_gb": 1,
                        "test_type": "quick_max_speed",
                    })
                self.assertTrue(result["success"], f"Expected success, got: {result}")
                self.assertEqual(result["status"], "started")
                self.assertEqual(len(bridge.started_threads), 1)
                self._cleanup_output_file(bridge, result["test_id"])

    def test_start_test_still_blocks_when_valid_test_is_running_with_corrupt_entry(self):
        bridge = _DummyControlBridge({
            "stale_corrupt": "corrupted",
            "active_1": {"status": "running"},
        })
        with (
            mock.patch("validation.validate_disk_path", return_value=True),
            mock.patch("validation.is_system_path", return_value=False),
            mock.patch("validation.check_available_space", return_value=True),
        ):
            result = bridge.start_test({
                "disk_path": self.temp_dir.name,
                "size_gb": 1,
                "test_type": "quick_max_speed",
            })
        self.assertFalse(result["success"])
        self.assertIn("Test already running (ID: active_1)", result["error"])

    def test_start_test_valid_completed_state_remains_unchanged(self):
        bridge = _DummyControlBridge({
            "done_1": {"status": "completed"},
        })
        with (
            mock.patch("validation.validate_disk_path", return_value=True),
            mock.patch("validation.is_system_path", return_value=False),
            mock.patch("validation.check_available_space", return_value=True),
            mock.patch("test_control.threading.Thread", _ImmediateThread),
        ):
            result = bridge.start_test({
                "disk_path": self.temp_dir.name,
                "size_gb": 1,
                "test_type": "quick_max_speed",
            })
        self.assertTrue(result["success"])
        self.assertEqual(result["status"], "started")
        self._cleanup_output_file(bridge, result["test_id"])


if __name__ == "__main__":
    unittest.main()
