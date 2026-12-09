import importlib
import sys
import types
import unittest
from unittest.mock import MagicMock, patch


class TestEnhancedFioRunnerMetricsGuard(unittest.TestCase):
    def _make_runner(self, monitor):
        fake_psutil = types.ModuleType("psutil")
        with patch.dict(sys.modules, {"psutil": fake_psutil}):
            mod = importlib.import_module("diskbench.core.enhanced_fio_runner")
            runner = mod.EnhancedFioRunner.__new__(mod.EnhancedFioRunner)
            runner.monitor = monitor
            runner.logger = MagicMock()
            return runner

    def test_log_test_performance_metrics_ignores_none_result(self):
        monitor = MagicMock()
        runner = self._make_runner(monitor)

        runner._log_test_performance_metrics(None, {"test_id": "t1"})

        monitor.log_metric.assert_not_called()
        runner.logger.error.assert_not_called()

    def test_log_test_performance_metrics_ignores_non_dict_result(self):
        monitor = MagicMock()
        runner = self._make_runner(monitor)

        runner._log_test_performance_metrics(["jobs"], {"test_id": "t1"})

        monitor.log_metric.assert_not_called()
        runner.logger.error.assert_not_called()

    def test_log_test_performance_metrics_ignores_missing_jobs_or_monitor(self):
        monitor = MagicMock()
        runner = self._make_runner(monitor)

        runner._log_test_performance_metrics({"summary": {}}, {"test_id": "t1"})
        monitor.log_metric.assert_not_called()

        runner_no_monitor = self._make_runner(None)
        runner_no_monitor._log_test_performance_metrics({"jobs": []}, {"test_id": "t1"})

    def test_log_test_performance_metrics_logs_valid_result(self):
        monitor = MagicMock()
        runner = self._make_runner(monitor)
        valid_result = {
            "jobs": [
                {
                    "jobname": "seq_read",
                    "read": {"bw": 500000, "iops": 12000, "lat_ns": {"mean": 150000}},
                    "write": {"bw": 250000, "iops": 6000, "lat_ns": {"mean": 200000}},
                    "usr_cpu": 5.5,
                    "sys_cpu": 2.5,
                    "job_runtime": 1000,
                }
            ],
            "summary": {
                "total_read_bw": 500000,
                "total_write_bw": 250000,
                "total_read_iops": 12000,
                "total_write_iops": 6000,
            },
        }

        runner._log_test_performance_metrics(valid_result, {"test_id": "t1"})

        logged_names = [call.args[0] for call in monitor.log_metric.call_args_list]
        self.assertIn("fio_read_bandwidth_kbs", logged_names)
        self.assertIn("fio_write_bandwidth_kbs", logged_names)
        self.assertIn("fio_runtime_seconds", logged_names)
        self.assertIn("fio_total_read_bandwidth_kbs", logged_names)
        runner.logger.error.assert_not_called()


if __name__ == "__main__":
    unittest.main()
