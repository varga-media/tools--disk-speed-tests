"""Regression tests for non-numeric/non-finite sensor readings in SystemHealthChecker.check_system_temperatures."""

import importlib
import sys
import types
import unittest
from unittest.mock import patch


def _make_sensor(label, current, high=80.0, critical=90.0):
    return types.SimpleNamespace(
        label=label,
        current=current,
        high=high,
        critical=critical,
    )


class TestCheckSystemTemperaturesGuard(unittest.TestCase):
    """Ensure invalid sensor.current values do not abort temperature checks."""

    def _run_temp_check(self, temps_dict):
        fake_psutil = types.SimpleNamespace(
            sensors_temperatures=lambda: temps_dict
        )
        if "psutil" in sys.modules:
            import diskbench.core.health_checks as hc_mod

            with patch.object(hc_mod, "psutil", fake_psutil):
                checker = hc_mod.SystemHealthChecker()
                return checker.check_system_temperatures(), hc_mod.HealthStatus

        with patch.dict(sys.modules, {"psutil": fake_psutil}):
            hc_mod = importlib.import_module("diskbench.core.health_checks")
            try:
                with patch.object(hc_mod, "psutil", fake_psutil):
                    checker = hc_mod.SystemHealthChecker()
                    return checker.check_system_temperatures(), hc_mod.HealthStatus
            finally:
                sys.modules.pop("diskbench.core.health_checks", None)

    def test_none_sensor_does_not_mask_critical_temperature(self):
        temps = {
            "coretemp": [
                _make_sensor("Broken", None),
                _make_sensor("Core 0", 95.0),
            ]
        }
        result, HealthStatus = self._run_temp_check(temps)
        self.assertEqual(result.status, HealthStatus.CRITICAL)
        self.assertEqual(len(result.details["temperatures"]), 1)
        self.assertEqual(result.details["temperatures"][0]["temperature_celsius"], 95.0)
        self.assertEqual(len(result.details["critical_temps"]), 1)

    def test_nan_and_bool_sensors_are_skipped_without_masking_warning(self):
        temps = {
            "coretemp": [
                _make_sensor("NaN Sensor", float("nan")),
                _make_sensor("Bool Sensor", True),
                _make_sensor("Core 1", 85.0),
            ]
        }
        result, HealthStatus = self._run_temp_check(temps)
        self.assertEqual(result.status, HealthStatus.WARNING)
        self.assertEqual(len(result.details["temperatures"]), 1)
        self.assertEqual(result.details["temperatures"][0]["temperature_celsius"], 85.0)
        self.assertEqual(len(result.details["warning_temps"]), 1)

    def test_valid_normal_temperatures_remain_healthy(self):
        temps = {
            "coretemp": [
                _make_sensor("Core 0", 45.0),
                _make_sensor("Core 1", 50.5),
            ]
        }
        result, HealthStatus = self._run_temp_check(temps)
        self.assertEqual(result.status, HealthStatus.HEALTHY)
        self.assertEqual(len(result.details["temperatures"]), 2)
        self.assertEqual(result.details["critical_temps"], [])
        self.assertEqual(result.details["warning_temps"], [])


if __name__ == "__main__":
    unittest.main()
