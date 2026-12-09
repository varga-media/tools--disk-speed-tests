"""Regression tests for EnhancedFioRunner._log_test_performance_metrics."""

import importlib
import logging
import sys
import types
import unittest
from unittest.mock import MagicMock, patch


class TestEnhancedFioRunnerLogMetricsRegression(unittest.TestCase):
    """Ensure malformed/None job fields do not abort metric logging."""

    def setUp(self):
        fake_psutil = types.ModuleType("psutil")
        self._modules_patch = patch.dict(sys.modules, {"psutil": fake_psutil})
        self._modules_patch.start()
        self.addCleanup(self._modules_patch.stop)

        mod = importlib.import_module("diskbench.core.enhanced_fio_runner")
        self.runner = mod.EnhancedFioRunner.__new__(mod.EnhancedFioRunner)
        self.runner.logger = logging.getLogger("test_enhanced_fio_runner_log_metrics")
        self.runner.monitor = MagicMock()

    def test_valid_result_logs_job_and_summary_metrics(self):
        result = {
            "jobs": [
                {
                    "jobname": "seq_read",
                    "read": {"bw": 512000, "iops": 12000, "lat_ns": {"mean": 45000}},
                    "write": {"bw": 256000, "iops": 6000, "lat_ns": {"mean": 80000}},
                    "usr_cpu": 5.5,
                    "sys_cpu": 2.5,
                    "job_runtime": 2500,
                }
            ],
            "summary": {
                "total_read_bw": 512000,
                "total_write_bw": 256000,
                "total_read_iops": 12000,
                "total_write_iops": 6000,
            },
        }
        self.runner._log_test_performance_metrics(result, {"test_id": "abc123"})

        logged = {
            call.args[0]: call.args[1]
            for call in self.runner.monitor.log_metric.call_args_list
        }
        self.assertEqual(logged["fio_read_bandwidth_kbs"], 512000)
        self.assertEqual(logged["fio_read_iops"], 12000)
        self.assertEqual(logged["fio_read_latency_ns"], 45000)
        self.assertEqual(logged["fio_write_bandwidth_kbs"], 256000)
        self.assertEqual(logged["fio_write_iops"], 6000)
        self.assertEqual(logged["fio_write_latency_ns"], 80000)
        self.assertEqual(logged["fio_cpu_user_percent"], 5.5)
        self.assertEqual(logged["fio_cpu_system_percent"], 2.5)
        self.assertEqual(logged["fio_runtime_seconds"], 2.5)
        self.assertEqual(logged["fio_total_read_bandwidth_kbs"], 512000)
        self.assertEqual(logged["fio_total_write_bandwidth_kbs"], 256000)
        self.assertEqual(logged["fio_total_read_iops"], 12000)
        self.assertEqual(logged["fio_total_write_iops"], 6000)

    def test_malformed_jobs_and_none_fields_do_not_abort_summary_logging(self):
        result = {
            "jobs": [
                None,
                {
                    "jobname": "partial",
                    "read": None,
                    "write": {"bw": 100, "iops": 10, "lat_ns": "bad"},
                    "job_runtime": None,
                },
                {
                    "jobname": "read_bad_lat",
                    "read": {"bw": 200, "iops": 20, "lat_ns": 123},
                    "write": None,
                    "job_runtime": True,
                },
            ],
            "summary": {
                "total_read_bw": 200,
                "total_write_bw": 100,
                "total_read_iops": 20,
                "total_write_iops": 10,
            },
        }
        self.runner._log_test_performance_metrics(result, None)

        logged = {
            call.args[0]: call.args[1]
            for call in self.runner.monitor.log_metric.call_args_list
        }
        self.assertEqual(logged["fio_total_read_bandwidth_kbs"], 200)
        self.assertEqual(logged["fio_total_write_bandwidth_kbs"], 100)
        self.assertEqual(logged["fio_read_latency_ns"], 0)
        self.assertEqual(logged["fio_write_latency_ns"], 0)
        self.assertEqual(logged["fio_runtime_seconds"], 0.0)

    def test_none_jobs_and_non_dict_summary_do_not_crash(self):
        result = {
            "jobs": None,
            "summary": {
                "total_read_bw": 999,
                "total_write_bw": 0,
                "total_read_iops": 50,
                "total_write_iops": 0,
            },
        }
        self.runner._log_test_performance_metrics(result, {"test_id": "t1"})
        logged = {
            call.args[0]: call.args[1]
            for call in self.runner.monitor.log_metric.call_args_list
        }
        self.assertEqual(logged["fio_total_read_bandwidth_kbs"], 999)

        self.runner.monitor.reset_mock()
        self.runner._log_test_performance_metrics({"jobs": [], "summary": None}, {})
        self.runner.monitor.log_metric.assert_not_called()


if __name__ == "__main__":
    unittest.main()
