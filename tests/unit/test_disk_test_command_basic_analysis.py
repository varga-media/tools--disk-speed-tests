"""Regression tests for DiskTestCommand._basic_analysis edge cases."""

import unittest

from diskbench.commands.test import DiskTestCommand


class TestDiskTestCommandBasicAnalysis(unittest.TestCase):
    """Verify _basic_analysis handles missing, None, and non-numeric summary fields."""

    def setUp(self):
        self.cmd = DiskTestCommand.__new__(DiskTestCommand)

    def test_none_fio_results_does_not_crash(self):
        result = self.cmd._basic_analysis(None)
        self.assertEqual(result['read_performance'], 'poor')
        self.assertEqual(result['write_performance'], 'poor')
        self.assertEqual(result['latency_performance'], 'excellent')
        self.assertEqual(result['overall_score'], 6)
        self.assertEqual(result['performance_class'], 'fair')

    def test_none_summary_does_not_crash(self):
        result = self.cmd._basic_analysis({'summary': None})
        self.assertEqual(result['read_performance'], 'poor')
        self.assertEqual(result['write_performance'], 'poor')
        self.assertEqual(result['performance_class'], 'fair')

    def test_none_and_non_numeric_metrics_do_not_crash(self):
        result = self.cmd._basic_analysis({
            'summary': {
                'total_read_iops': None,
                'total_write_iops': 'invalid',
                'avg_read_latency': None,
                'avg_write_latency': True,
            }
        })
        self.assertEqual(result['read_performance'], 'poor')
        self.assertEqual(result['write_performance'], 'poor')
        self.assertEqual(result['latency_performance'], 'excellent')
        self.assertEqual(result['overall_score'], 6)
        self.assertEqual(result['performance_class'], 'fair')

    def test_valid_summary_backward_compatibility(self):
        result = self.cmd._basic_analysis({
            'summary': {
                'total_read_iops': 60000,
                'total_write_iops': 45000,
                'avg_read_latency': 0.5,
                'avg_write_latency': 0.7,
            }
        })
        self.assertEqual(result['read_performance'], 'excellent')
        self.assertEqual(result['write_performance'], 'excellent')
        self.assertEqual(result['latency_performance'], 'excellent')
        self.assertEqual(result['overall_score'], 12)
        self.assertEqual(result['performance_class'], 'excellent')

    def test_overflow_int_metrics_do_not_crash(self):
        result = self.cmd._basic_analysis({
            'summary': {
                'total_read_iops': 10 ** 400,
                'total_write_iops': 10 ** 400,
                'avg_read_latency': 10 ** 400,
                'avg_write_latency': 10 ** 400,
            }
        })
        self.assertEqual(result['read_performance'], 'poor')
        self.assertEqual(result['write_performance'], 'poor')
        self.assertEqual(result['latency_performance'], 'excellent')
        self.assertEqual(result['overall_score'], 6)
        self.assertEqual(result['performance_class'], 'fair')

    def test_non_finite_float_metrics_fallback_to_zero(self):
        result = self.cmd._basic_analysis({
            'summary': {
                'total_read_iops': float('inf'),
                'total_write_iops': float('nan'),
                'avg_read_latency': float('-inf'),
                'avg_write_latency': float('nan'),
            }
        })
        self.assertEqual(result['read_performance'], 'poor')
        self.assertEqual(result['write_performance'], 'poor')
        self.assertEqual(result['latency_performance'], 'excellent')
        self.assertEqual(result['overall_score'], 6)
        self.assertEqual(result['performance_class'], 'fair')


if __name__ == '__main__':
    unittest.main()
