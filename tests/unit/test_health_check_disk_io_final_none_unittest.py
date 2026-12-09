"""Regression tests for SystemHealthChecker.check_disk_io_performance when final_io is None."""
import importlib
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch


class TestCheckDiskIOPerformanceFinalNone(unittest.TestCase):
    """Ensure missing final disk I/O counters are handled cleanly without AttributeError."""

    def setUp(self):
        psutil_stub = ModuleType("psutil")
        self.psutil_modules = patch.dict(sys.modules, {"psutil": psutil_stub})
        self.psutil_modules.start()
        self.addCleanup(self.psutil_modules.stop)
        self.health_checks = importlib.import_module("diskbench.core.health_checks")
        self.HealthStatus = self.health_checks.HealthStatus
        self.SystemHealthChecker = self.health_checks.SystemHealthChecker

    def test_final_io_none_returns_unavailable_without_error(self):
        initial_io = SimpleNamespace(
            read_bytes=1000,
            write_bytes=2000,
            read_count=10,
            write_count=20,
        )
        checker = self.SystemHealthChecker()
        with patch.object(
            self.health_checks.psutil,
            "disk_io_counters",
            side_effect=[initial_io, None],
            create=True,
        ), patch.object(self.health_checks.time, "sleep"):
            result = checker.check_disk_io_performance()

        self.assertEqual(result.name, "disk_io_performance")
        self.assertEqual(result.status, self.HealthStatus.UNKNOWN)
        self.assertEqual(result.message, "Disk I/O counters not available")
        self.assertEqual(result.details, {"io_counters_available": False})

    def test_valid_initial_and_final_io_preserves_metrics(self):
        initial_io = SimpleNamespace(
            read_bytes=1000,
            write_bytes=2000,
            read_count=10,
            write_count=20,
        )
        final_io = SimpleNamespace(
            read_bytes=5000,
            write_bytes=4000,
            read_count=30,
            write_count=50,
        )
        checker = self.SystemHealthChecker()
        with patch.object(
            self.health_checks.psutil,
            "disk_io_counters",
            side_effect=[initial_io, final_io],
            create=True,
        ), patch.object(self.health_checks.time, "sleep"):
            result = checker.check_disk_io_performance()

        self.assertEqual(result.name, "disk_io_performance")
        self.assertEqual(result.status, self.HealthStatus.HEALTHY)
        self.assertEqual(result.details["read_bytes_per_second"], 8000)
        self.assertEqual(result.details["write_bytes_per_second"], 4000)
        self.assertEqual(result.details["total_io_ops"], 50)
        self.assertAlmostEqual(result.details["estimated_avg_latency_ms"], 10.0)


if __name__ == "__main__":
    unittest.main()
