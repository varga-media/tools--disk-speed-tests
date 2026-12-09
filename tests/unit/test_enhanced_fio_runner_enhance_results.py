"""Regression tests for EnhancedFioRunner._enhance_results_with_monitoring."""

import importlib
import sys
import types
import unittest
from unittest.mock import MagicMock, patch


class TestEnhanceResultsWithMonitoring(unittest.TestCase):
    """Ensure _enhance_results_with_monitoring handles non-dict results safely."""

    def _make_runner(self):
        with patch.dict(sys.modules, {"psutil": types.ModuleType("psutil")}):
            module = importlib.import_module("diskbench.core.enhanced_fio_runner")
            runner = object.__new__(module.EnhancedFioRunner)
        runner.monitor = MagicMock()
        runner.monitor.get_system_metrics.return_value = {"cpu": {"percent": 12.5}}
        runner.monitor.metrics = {"fio_test_abc123_duration_seconds": [{"value": 1.5}]}
        runner.monitor.get_metric_summary.return_value = {"count": 1, "avg": 1.5}
        return runner

    def test_returns_non_dict_result_unchanged(self):
        runner = self._make_runner()
        for bad_result in (None, "raw-error", ["unexpected"], 42):
            self.assertEqual(
                runner._enhance_results_with_monitoring(bad_result, "abc123", "fio_test_abc123"),
                bad_result,
            )
        runner.monitor.get_system_metrics.assert_not_called()

    def test_valid_dict_result_is_enhanced_with_monitoring_metadata(self):
        runner = self._make_runner()
        result = {"jobs": [], "summary": {"total_read_bw": 1024}}

        enhanced = runner._enhance_results_with_monitoring(result, "abc123", "fio_test_abc123")

        self.assertIs(enhanced, result)
        self.assertIn("monitoring", enhanced)
        self.assertEqual(enhanced["monitoring"]["test_id"], "abc123")
        self.assertEqual(enhanced["monitoring"]["operation_name"], "fio_test_abc123")
        self.assertTrue(enhanced["monitoring"]["monitoring_enabled"])
        self.assertEqual(
            enhanced["monitoring"]["fio_test_abc123_duration_seconds_summary"],
            {"count": 1, "avg": 1.5},
        )

    def test_returns_dict_unchanged_when_monitor_is_none(self):
        runner = self._make_runner()
        runner.monitor = None
        result = {"jobs": []}

        enhanced = runner._enhance_results_with_monitoring(result, "abc123", "fio_test_abc123")

        self.assertIs(enhanced, result)
        self.assertNotIn("monitoring", enhanced)


if __name__ == "__main__":
    unittest.main()
