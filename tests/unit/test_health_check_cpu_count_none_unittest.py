"""Regression coverage for hosts where psutil cannot determine CPU count."""

import unittest
import importlib
import sys
from types import ModuleType
from unittest.mock import patch


class CpuCountUnavailableTests(unittest.TestCase):
    def setUp(self):
        psutil_stub = ModuleType("psutil")
        self.psutil_modules = patch.dict(sys.modules, {"psutil": psutil_stub})
        self.psutil_modules.start()
        self.addCleanup(self.psutil_modules.stop)
        self.health_checks = importlib.import_module("diskbench.core.health_checks")
        self.HealthStatus = self.health_checks.HealthStatus
        self.SystemHealthChecker = self.health_checks.SystemHealthChecker

    def test_cpu_count_none_does_not_turn_valid_cpu_check_critical(self):
        for cpu_count in (None, 0):
            with self.subTest(cpu_count=cpu_count):
                checker = self.SystemHealthChecker()
                with (
                    patch.object(self.health_checks.psutil, "cpu_percent", return_value=25.0, create=True),
                    patch.object(self.health_checks.psutil, "cpu_count", return_value=cpu_count, create=True),
                    patch.object(self.health_checks.os, "getloadavg", return_value=(1.0, 0.8, 0.5)),
                    patch.object(self.health_checks.psutil, "cpu_freq", return_value=None, create=True),
                ):
                    result = checker.check_cpu_usage()

                self.assertEqual(result.status, self.HealthStatus.HEALTHY)
                self.assertEqual(result.details["cpu_count"], cpu_count)
                self.assertIsNone(result.details["load_average_normalized_percent"])

    def test_known_cpu_count_keeps_normalized_load(self):
        checker = self.SystemHealthChecker()
        with (
            patch.object(self.health_checks.psutil, "cpu_percent", return_value=25.0, create=True),
            patch.object(self.health_checks.psutil, "cpu_count", return_value=4, create=True),
            patch.object(self.health_checks.os, "getloadavg", return_value=(2.0, 1.0, 0.5)),
            patch.object(self.health_checks.psutil, "cpu_freq", return_value=None, create=True),
        ):
            result = checker.check_cpu_usage()

        self.assertEqual(result.status, self.HealthStatus.HEALTHY)
        self.assertEqual(result.details["load_average_normalized_percent"], 50.0)


if __name__ == "__main__":
    unittest.main()
