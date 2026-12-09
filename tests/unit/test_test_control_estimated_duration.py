"""Regression tests for estimated_duration mapping in TestControlMixin._start_test."""

import logging
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock


class _DummyBridge:
    """Minimal harness combining TestControlMixin without spawning subprocesses."""

    def __init__(self, mixin_cls):
        self.__class__ = type("DummyBridge", (mixin_cls, _DummyBridge), {})
        self.test_start_lock = threading.Lock()
        self.running_tests = {}
        self.logger = logging.getLogger("test_test_control_estimated_duration")
        self.started_threads = []

    def _verify_fio(self):
        return {"available": True}

    def _run_test_thread(self, test_id, args, estimated_duration):
        self.started_threads.append((test_id, args, estimated_duration))

    def _generate_custom_fio_config(self, custom_params):
        fd, path = tempfile.mkstemp(suffix=".fio", prefix="test-custom-")
        os.close(fd)
        return path


class TestControlEstimatedDurationTest(unittest.TestCase):
    """Ensure canonical and legacy ProRes test IDs receive 9300s estimated_duration."""

    def setUp(self):
        bridge_dir = str(Path(__file__).resolve().parents[2] / "bridge-server")
        if bridge_dir not in sys.path:
            sys.path.insert(0, bridge_dir)
            self.addCleanup(lambda: sys.path.remove(bridge_dir) if bridge_dir in sys.path else None)
        import test_control  # noqa: PLC0415

        self.test_control = test_control
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)

    def _start_and_collect(self, test_type, extra_params=None):
        bridge = _DummyBridge(self.test_control.TestControlMixin)
        captured_args = []

        class _FakeThread:
            def __init__(self, target, args=()):
                self.target = target
                self.args = args
                self.daemon = False

            def start(self):
                captured_args.append(self.args)

        params = {"disk_path": self.temp_dir.name, "size_gb": 1, "test_type": test_type}
        if extra_params:
            params.update(extra_params)

        with (
            mock.patch.object(self.test_control, "resolve_benchmark_directory", return_value=self.temp_dir.name),
            mock.patch.object(self.test_control.threading, "Thread", _FakeThread),
            mock.patch("validation.validate_disk_path", return_value=True),
            mock.patch("validation.is_system_path", return_value=False),
            mock.patch("validation.check_available_space", return_value=True),
        ):
            result = bridge.start_test(params)

        if result.get("success"):
            test_id = result["test_id"]
            output_file = bridge.running_tests[test_id].get("output_file")
            if output_file and os.path.exists(output_file):
                os.unlink(output_file)
            if captured_args:
                args_list = captured_args[0][1]
                if "--custom-config" in args_list:
                    cfg_path = args_list[args_list.index("--custom-config") + 1]
                    if os.path.exists(cfg_path):
                        os.unlink(cfg_path)

        return result, bridge, captured_args

    def test_prores_422_canonical_and_legacy_get_9300s_duration(self):
        for test_type in ("prores_422_real", "qlab_prores_422_show"):
            with self.subTest(test_type=test_type):
                result, bridge, captured_args = self._start_and_collect(test_type)
                self.assertTrue(result["success"], result)
                test_id = result["test_id"]
                self.assertEqual(bridge.running_tests[test_id]["diskbench_test_type"], "prores_422_real")
                self.assertEqual(bridge.running_tests[test_id]["estimated_duration"], 9300)
                self.assertEqual(captured_args[0][2], 9300)

    def test_prores_422_hq_canonical_and_legacy_get_9300s_duration(self):
        for test_type in ("prores_422_hq_real", "qlab_prores_hq_show"):
            with self.subTest(test_type=test_type):
                result, bridge, captured_args = self._start_and_collect(test_type)
                self.assertTrue(result["success"], result)
                test_id = result["test_id"]
                self.assertEqual(bridge.running_tests[test_id]["diskbench_test_type"], "prores_422_hq_real")
                self.assertEqual(bridge.running_tests[test_id]["estimated_duration"], 9300)
                self.assertEqual(captured_args[0][2], 9300)

    def test_other_test_types_preserve_existing_durations(self):
        cases = [
            ("quick_max_mix", None, 60),
            ("quick_max_speed", None, 60),
            ("thermal_maximum", None, 5400),
            ("thermal_maximum_analyser", None, 5400),
            ("custom", {"custom_params": {"duration": 120, "block_size": "1M"}}, 120),
        ]
        for test_type, extra, expected in cases:
            with self.subTest(test_type=test_type):
                result, bridge, captured_args = self._start_and_collect(test_type, extra)
                self.assertTrue(result["success"], result)
                test_id = result["test_id"]
                self.assertEqual(bridge.running_tests[test_id]["estimated_duration"], expected)
                self.assertEqual(captured_args[0][2], expected)


if __name__ == "__main__":
    unittest.main()
