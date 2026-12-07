import unittest

from diskbench.core.fio_runner import FioRunner


class TestFioRunnerNullSummaryMetrics(unittest.TestCase):
    def _make_runner(self):
        runner = FioRunner.__new__(FioRunner)
        runner.fio_path = "/usr/local/bin/fio"
        return runner

    def test_calculate_summary_handles_null_and_non_numeric_metrics(self):
        runner = self._make_runner()
        jobs = [
            {
                "read": {"iops": None, "bw": None, "bw_bytes": None},
                "write": {"iops": "bad", "bw": 0, "bw_bytes": None},
                "job_runtime": None,
            },
            {
                "read": {"iops": True, "bw": False, "bw_bytes": "invalid"},
                "write": {"iops": 50, "bw": 0, "bw_bytes": 2048},
                "job_runtime": 1500,
            },
        ]

        summary = runner._calculate_summary(jobs)

        self.assertEqual(summary["total_read_iops"], 0)
        self.assertEqual(summary["total_write_iops"], 50)
        self.assertEqual(summary["total_read_bw"], 0)
        self.assertAlmostEqual(summary["total_write_bw"], 2.0)
        self.assertEqual(summary["total_runtime"], 1500)

    def test_process_fio_results_with_null_metrics_succeeds(self):
        runner = self._make_runner()
        raw = {
            "fio version": "fio-3.36",
            "timestamp": 1700000000,
            "jobs": [
                {
                    "jobname": "job1",
                    "read": {"iops": None, "bw": None, "bw_bytes": None, "lat_ns": {"mean": 1_000_000}},
                    "write": {"iops": None, "bw": None, "bw_bytes": None, "lat_ns": {"mean": 2_000_000}},
                    "trim": {},
                    "job_runtime": None,
                }
            ],
        }

        processed = runner._process_fio_results(raw)

        self.assertNotIn("error", processed)
        self.assertEqual(processed["summary"]["total_read_iops"], 0)
        self.assertEqual(processed["summary"]["total_write_iops"], 0)
        self.assertEqual(processed["summary"]["total_read_bw"], 0)
        self.assertEqual(processed["summary"]["total_write_bw"], 0)
        self.assertEqual(processed["summary"]["total_runtime"], 0)
        self.assertAlmostEqual(processed["summary"]["avg_read_latency"], 1.0)
        self.assertAlmostEqual(processed["summary"]["avg_write_latency"], 2.0)

    def test_calculate_summary_valid_metrics_unchanged(self):
        runner = self._make_runner()
        jobs = [
            {
                "read": {"iops": 100.5, "bw": 1024, "bw_bytes": 0, "lat_ns": {"mean": 2_000_000}},
                "write": {"iops": 200, "bw": 0, "bw_bytes": 4096, "lat_ns": {"mean": 4_000_000}},
                "job_runtime": 5000,
            },
            {
                "read": {"iops": 50, "bw": 512, "bw_bytes": 0, "lat_ns": {"mean": 4_000_000}},
                "write": {"iops": 25.5, "bw": 256, "bw_bytes": 0, "lat_ns": {"mean": 6_000_000}},
                "job_runtime": 3000,
            },
        ]

        summary = runner._calculate_summary(jobs)

        self.assertAlmostEqual(summary["total_read_iops"], 150.5)
        self.assertAlmostEqual(summary["total_write_iops"], 225.5)
        self.assertAlmostEqual(summary["total_read_bw"], 1536)
        self.assertAlmostEqual(summary["total_write_bw"], 260.0)
        self.assertEqual(summary["total_runtime"], 5000)
        self.assertAlmostEqual(summary["avg_read_latency"], 3.0)
        self.assertAlmostEqual(summary["avg_write_latency"], 5.0)


if __name__ == "__main__":
    unittest.main()
