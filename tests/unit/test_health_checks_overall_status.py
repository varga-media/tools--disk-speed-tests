"""Regression tests for SystemHealthChecker._determine_overall_status."""

import sys
import types
import unittest
from unittest.mock import patch

HealthCheckResult = HealthStatus = SystemHealthChecker = None


def _make_result(name: str, status: HealthStatus) -> HealthCheckResult:
    return HealthCheckResult(
        name=name,
        status=status,
        message=f"{name}: {status.value}",
        details={},
        timestamp=1.0,
        duration_ms=1.0,
    )


class TestDetermineOverallStatus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        global HealthCheckResult, HealthStatus, SystemHealthChecker
        psutil_stub = types.ModuleType("psutil")
        with patch.dict(sys.modules, {"psutil": psutil_stub}):
            from diskbench.core.health_checks import (
                HealthCheckResult,
                HealthStatus,
                SystemHealthChecker,
            )
            globals().update(
                HealthCheckResult=HealthCheckResult,
                HealthStatus=HealthStatus,
                SystemHealthChecker=SystemHealthChecker,
            )

    def setUp(self):
        self.checker = SystemHealthChecker()

    def test_empty_results_returns_unknown_not_healthy(self):
        self.assertEqual(self.checker._determine_overall_status([]), "unknown")

    def test_get_health_summary_empty_results_is_unknown(self):
        summary = self.checker.get_health_summary(results=[])
        self.assertEqual(summary["total_checks"], 0)
        self.assertEqual(summary["overall_status"], "unknown")

    def test_valid_status_precedence_preserved(self):
        healthy = [_make_result("disk", HealthStatus.HEALTHY)]
        self.assertEqual(self.checker._determine_overall_status(healthy), "healthy")

        warning = [
            _make_result("disk", HealthStatus.HEALTHY),
            _make_result("cpu", HealthStatus.WARNING),
        ]
        self.assertEqual(self.checker._determine_overall_status(warning), "warning")

        critical = [
            _make_result("disk", HealthStatus.WARNING),
            _make_result("mem", HealthStatus.CRITICAL),
        ]
        self.assertEqual(self.checker._determine_overall_status(critical), "critical")

        unknown = [
            _make_result("disk", HealthStatus.HEALTHY),
            _make_result("net", HealthStatus.UNKNOWN),
        ]
        self.assertEqual(self.checker._determine_overall_status(unknown), "unknown")


if __name__ == "__main__":
    unittest.main()
