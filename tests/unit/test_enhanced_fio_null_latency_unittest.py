import sys
import types
import unittest
from unittest.mock import Mock, patch


class NullLatencyMetricsTest(unittest.TestCase):
    def test_null_latency_does_not_skip_other_metrics(self):
        with patch.dict(sys.modules, {'psutil': types.ModuleType('psutil')}):
            from diskbench.core.enhanced_fio_runner import EnhancedFioRunner
            with patch('diskbench.core.enhanced_fio_runner.FioRunner.__init__', return_value=None):
                runner = EnhancedFioRunner(enable_monitoring=True)
        runner.monitor = Mock()
        result = {
            'jobs': [{
                'jobname': 'edge',
                'read': {'bw': 12, 'iops': 3, 'lat_ns': None},
                'write': {'bw': 8, 'iops': 2, 'lat_ns': {'mean': 500}},
                'job_runtime': 1000,
            }],
            'summary': {'total_read_bw': 12, 'total_write_bw': 8,
                        'total_read_iops': 3, 'total_write_iops': 2},
        }

        runner._log_test_performance_metrics(result, {'test_id': 'edge'})

        names = [call.args[0] for call in runner.monitor.log_metric.call_args_list]
        self.assertIn('fio_read_latency_ns', names)
        self.assertIn('fio_write_latency_ns', names)
        self.assertIn('fio_total_read_bandwidth_kbs', names)


    def test_numeric_latency_values_are_preserved(self):
        with patch.dict(sys.modules, {'psutil': types.ModuleType('psutil')}):
            from diskbench.core.enhanced_fio_runner import EnhancedFioRunner
            with patch('diskbench.core.enhanced_fio_runner.FioRunner.__init__', return_value=None):
                runner = EnhancedFioRunner(enable_monitoring=True)
        runner.monitor = Mock()
        result = {
            'jobs': [{'read': {'lat_ns': {'mean': 1250}},
                      'write': {'lat_ns': {'mean': 2500}}}],
        }

        runner._log_test_performance_metrics(result, {})

        metrics = {call.args[0]: call.args[1]
                   for call in runner.monitor.log_metric.call_args_list}
        self.assertEqual(metrics['fio_read_latency_ns'], 1250)
        self.assertEqual(metrics['fio_write_latency_ns'], 2500)


if __name__ == '__main__':
    unittest.main()
