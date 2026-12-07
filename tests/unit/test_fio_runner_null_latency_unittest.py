import unittest
from unittest.mock import patch

from diskbench.core.fio_runner import FioRunner


class TestFioRunnerNullLatency(unittest.TestCase):
    def _make_runner(self):
        with patch.object(FioRunner, "_find_fio_binary", return_value="/tmp/fio"):
            return FioRunner()

    def test_calculate_summary_handles_null_latency_mean_and_dict(self):
        runner = self._make_runner()
        jobs = [
            {
                "read": {"iops": 100, "bw": 1024, "lat_ns": {"mean": None}},
                "write": {"iops": 50, "bw": 512, "lat_ns": None},
                "job_runtime": 1000,
            },
            {
                "read": {"iops": 200, "bw": 2048, "lat_ns": {"mean": True}},
                "write": {"iops": 25, "bw": 256, "lat_ns": {"mean": 4_000_000}},
                "job_runtime": 2000,
            },
        ]

        summary = runner._calculate_summary(jobs)

        self.assertEqual(summary["total_read_iops"], 300)
        self.assertEqual(summary["total_write_iops"], 75)
        self.assertEqual(summary["total_read_bw"], 3072)
        self.assertEqual(summary["total_write_bw"], 768)
        self.assertEqual(summary["avg_read_latency"], 0)
        self.assertAlmostEqual(summary["avg_write_latency"], 4.0)
        self.assertEqual(summary["total_runtime"], 2000)

    def test_process_fio_results_with_null_latency_mean_succeeds(self):
        runner = self._make_runner()
        fio_json = {
            "fio version": "fio-3.40",
            "timestamp": 123,
            "jobs": [
                {
                    "jobname": "job1",
                    "read": {"bw": 1024, "iops": 10, "lat_ns": {"mean": None}},
                    "write": {"bw": 512, "iops": 5, "lat_ns": {"mean": None}},
                    "trim": {},
                    "sync": {},
                    "job_runtime": 1000,
                }
            ],
        }

        result = runner._process_fio_results(fio_json)

        self.assertNotIn("error", result)
        self.assertEqual(result["summary"]["total_read_iops"], 10)
        self.assertEqual(result["summary"]["avg_read_latency"], 0)
        self.assertEqual(result["summary"]["avg_write_latency"], 0)

    def test_calculate_summary_valid_latencies_unchanged(self):
        runner = self._make_runner()
        jobs = [
            {
                "read": {"iops": 100, "bw_bytes": 1024 * 1024, "lat_ns": {"mean": 2_000_000}},
                "write": {"iops": 50, "bw": 2048, "lat_ns": {"mean": 4_000_000}},
                "job_runtime": 2000,
            }
        ]

        summary = runner._calculate_summary(jobs)

        self.assertEqual(summary["total_read_iops"], 100)
        self.assertEqual(summary["total_write_iops"], 50)
        self.assertEqual(summary["total_read_bw"], 1024)
        self.assertEqual(summary["total_write_bw"], 2048)
        self.assertAlmostEqual(summary["avg_read_latency"], 2.0)
        self.assertAlmostEqual(summary["avg_write_latency"], 4.0)
        self.assertEqual(summary["total_runtime"], 2000)


if __name__ == "__main__":
    unittest.main()
