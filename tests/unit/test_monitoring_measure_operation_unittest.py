import importlib
import sys
import tempfile
import types
import unittest
from unittest.mock import patch


def _make_fake_psutil():
    fake = types.ModuleType("psutil")
    fake.cpu_percent = lambda interval=0.1: 10.0
    fake.cpu_count = lambda: 4
    fake.cpu_freq = lambda: types.SimpleNamespace(current=2400.0)
    fake.virtual_memory = lambda: types.SimpleNamespace(
        total=16 * 1024**3, available=8 * 1024**3, percent=50.0
    )
    fake.swap_memory = lambda: types.SimpleNamespace(total=0, used=0)
    fake.disk_io_counters = lambda: None
    fake.net_io_counters = lambda: None

    class _FakeProcess:
        pid = 1234

        def memory_info(self):
            return types.SimpleNamespace(rss=64 * 1024**2)

        def cpu_percent(self):
            return 1.0

        def num_threads(self):
            return 2

    fake.Process = _FakeProcess
    return fake


class TestMeasureOperation(unittest.TestCase):
    def _create_monitor(self, tmpdir):
        fake_psutil = _make_fake_psutil()
        with patch.dict(sys.modules, {"psutil": fake_psutil}):
            monitoring = importlib.import_module("diskbench.core.monitoring")
            return monitoring.PerformanceMonitor(log_dir=tmpdir)

    def test_measure_operation_does_not_log_success_on_keyboard_interrupt(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            monitor = self._create_monitor(tmpdir)
            with self.assertRaises(KeyboardInterrupt):
                with monitor.measure_operation("fio_run"):
                    raise KeyboardInterrupt("user cancelled")

            self.assertNotIn("fio_run_duration_seconds", monitor.metrics)

    def test_measure_operation_logs_success_on_normal_completion(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            monitor = self._create_monitor(tmpdir)
            with monitor.measure_operation("fio_ok", tags={"disk": "nvme0"}):
                pass

            self.assertIn("fio_ok_duration_seconds", monitor.metrics)
            entries = monitor.metrics["fio_ok_duration_seconds"]
            self.assertEqual(len(entries), 1)
            self.assertEqual(entries[0]["tags"]["status"], "success")
            self.assertEqual(entries[0]["tags"]["disk"], "nvme0")

    def test_measure_operation_logs_failure_on_standard_exception(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            monitor = self._create_monitor(tmpdir)
            with self.assertRaises(RuntimeError):
                with monitor.measure_operation("fio_err"):
                    raise RuntimeError("boom")

            self.assertIn("fio_err_duration_seconds", monitor.metrics)
            entries = monitor.metrics["fio_err_duration_seconds"]
            self.assertEqual(len(entries), 1)
            self.assertEqual(entries[0]["tags"]["status"], "failure")


if __name__ == "__main__":
    unittest.main()
