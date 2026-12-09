import math
import unittest

from diskbench.core.fio_runner import FioRunner


class TestFioSummaryNonFinite(unittest.TestCase):
    """Regression tests for non-finite float handling in FioRunner._calculate_summary."""

    def setUp(self):
        self.runner = FioRunner()

    def test_nonfinite_metrics_are_ignored_in_summary(self):
        jobs = [
            {
                "job_runtime": float("inf"),
                "read": {
                    "iops": float("nan"),
                    "bw": float("inf"),
                    "bw_bytes": float("-inf"),
                    "lat_ns": {"mean": float("inf")},
                },
                "write": {
                    "iops": float("-inf"),
                    "bw": 0,
                    "bw_bytes": float("nan"),
                    "lat_ns": {"mean": float("nan")},
                },
            }
        ]

        summary = self.runner._calculate_summary(jobs)

        for key, value in summary.items():
            self.assertTrue(
                math.isfinite(value),
                f"Expected finite value for {key}, got {value!r}",
            )
            self.assertEqual(value, 0, f"Expected 0 for {key}, got {value!r}")

    def test_valid_metrics_preserved_alongside_nonfinite_job(self):
        jobs = [
            {
                "job_runtime": 5000,
                "read": {
                    "iops": 100.5,
                    "bw": 256.0,
                    "lat_ns": {"mean": 2_000_000},
                },
                "write": {
                    "iops": 50.25,
                    "bw": 0,
                    "bw_bytes": 131072,
                    "lat_ns": {"mean": 4_000_000},
                },
            },
            {
                "job_runtime": float("nan"),
                "read": {
                    "iops": float("inf"),
                    "bw": float("nan"),
                    "lat_ns": {"mean": float("inf")},
                },
                "write": {
                    "iops": True,
                    "bw": None,
                    "lat_ns": "invalid",
                },
            },
        ]

        summary = self.runner._calculate_summary(jobs)

        self.assertAlmostEqual(summary["total_read_iops"], 100.5)
        self.assertAlmostEqual(summary["total_write_iops"], 50.25)
        self.assertAlmostEqual(summary["total_read_bw"], 256.0)
        self.assertAlmostEqual(summary["total_write_bw"], 128.0)
        self.assertAlmostEqual(summary["avg_read_latency"], 2.0)
        self.assertAlmostEqual(summary["avg_write_latency"], 4.0)
        self.assertEqual(summary["total_runtime"], 5000)


if __name__ == "__main__":
    unittest.main()
