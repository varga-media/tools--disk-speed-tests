import importlib
import math
import sys
import tempfile
import types
import unittest
from unittest.mock import patch


def _make_fake_psutil():
    fake = types.ModuleType("psutil")
    fake.cpu_percent = lambda interval=0.1: 12.5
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


class TestMonitoringMetricSummary(unittest.TestCase):
    def _create_monitor(self, tmpdir):
        fake_psutil = _make_fake_psutil()
        with patch.dict(sys.modules, {"psutil": fake_psutil}):
            monitoring = importlib.import_module("diskbench.core.monitoring")
            return monitoring.PerformanceMonitor(log_dir=tmpdir)

    def test_get_metric_summary_ignores_non_numeric_and_non_finite_values(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            monitor = self._create_monitor(tmpdir)
            monitor.log_metric("read_bw", 100.0, unit="MB/s")
            monitor.log_metric("read_bw", None, unit="MB/s")
            monitor.log_metric("read_bw", "corrupt", unit="MB/s")
            monitor.log_metric("read_bw", True, unit="MB/s")
            monitor.log_metric("read_bw", float("nan"), unit="MB/s")
            monitor.log_metric("read_bw", float("inf"), unit="MB/s")
            monitor.log_metric("read_bw", 200, unit="MB/s")

            summary = monitor.get_metric_summary("read_bw")
            self.assertEqual(summary["count"], 2)
            self.assertEqual(summary["min"], 100.0)
            self.assertEqual(summary["max"], 200)
            self.assertAlmostEqual(summary["avg"], 150.0)
            self.assertEqual(summary["latest"], 200)
            self.assertEqual(summary["unit"], "MB/s")

    def test_get_metric_summary_all_invalid_values_returns_no_values_error(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            monitor = self._create_monitor(tmpdir)
            monitor.log_metric("bad_metric", None)
            monitor.log_metric("bad_metric", float("nan"))

            summary = monitor.get_metric_summary("bad_metric")
            self.assertEqual(summary, {"error": "No values for metric"})

    def test_get_metric_summary_valid_numeric_values_backward_compatible(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            monitor = self._create_monitor(tmpdir)
            monitor.log_metric("latency_ms", 1.5, unit="ms")
            monitor.log_metric("latency_ms", 2.5, unit="ms")
            monitor.log_metric("latency_ms", 5.0, unit="ms")

            summary = monitor.get_metric_summary("latency_ms")
            self.assertEqual(summary["count"], 3)
            self.assertEqual(summary["min"], 1.5)
            self.assertEqual(summary["max"], 5.0)
            self.assertAlmostEqual(summary["avg"], 3.0)
            self.assertEqual(summary["latest"], 5.0)
            self.assertEqual(summary["unit"], "ms")

            missing = monitor.get_metric_summary("does_not_exist")
            self.assertEqual(missing, {"error": "Metric does_not_exist not found"})

    def test_get_metric_summary_does_not_overflow_finite_average(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            monitor = self._create_monitor(tmpdir)
            monitor.log_metric("large_metric", 1e308)
            monitor.log_metric("large_metric", 1e308)

            summary = monitor.get_metric_summary("large_metric")

            self.assertTrue(math.isfinite(summary["avg"]), summary)
            self.assertEqual(summary["avg"], 1e308)

    def test_get_metric_summary_zero_values_keep_zero_average(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            monitor = self._create_monitor(tmpdir)
            monitor.log_metric("zero_metric", 0.0)
            monitor.log_metric("zero_metric", 0)

            summary = monitor.get_metric_summary("zero_metric")

            self.assertEqual(summary["avg"], 0.0)

    def test_get_metric_summary_ignores_oversized_int_without_overflow(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            monitor = self._create_monitor(tmpdir)
            monitor.log_metric("huge_int", 100.0, unit="MB/s")
            monitor.log_metric("huge_int", 10**400, unit="MB/s")
            monitor.log_metric("huge_int", 200, unit="MB/s")

            summary = monitor.get_metric_summary("huge_int")

            self.assertEqual(summary["count"], 2)
            self.assertEqual(summary["min"], 100.0)
            self.assertEqual(summary["max"], 200)
            self.assertAlmostEqual(summary["avg"], 150.0)
            self.assertEqual(summary["latest"], 200)
            self.assertEqual(summary["unit"], "MB/s")

    def test_get_metric_summary_only_oversized_int_returns_no_values_error(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            monitor = self._create_monitor(tmpdir)
            monitor.log_metric("huge_int_only", 10**400)

            summary = monitor.get_metric_summary("huge_int_only")

            self.assertEqual(summary, {"error": "No values for metric"})


if __name__ == "__main__":
    unittest.main()
