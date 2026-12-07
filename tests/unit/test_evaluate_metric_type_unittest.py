"""Regression coverage for invalid numeric metric values."""
import unittest

from scripts import evaluate_results


class EvaluateMetricTypeTests(unittest.TestCase):
    def test_non_numeric_json_value_is_reported_as_value_error(self):
        with self.assertRaisesRegex(ValueError, "total_read_bw must be a non-negative, finite number"):
            evaluate_results.evaluate("quick_max_mix", {"total_read_bw": [], "total_read_iops": 0, "avg_read_latency": 0})

    def test_valid_numeric_metric_is_unchanged(self):
        result = evaluate_results.evaluate("quick_max_mix", {"total_read_bw": 600 * 1024, "total_read_iops": 30000, "avg_read_latency": 1})
        self.assertEqual(result["metrics"]["read_bw_mb"], 600.0)
        self.assertEqual(result["status"], "excellent")


if __name__ == "__main__":
    unittest.main()
