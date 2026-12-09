import unittest

from diskbench.core.fio_runner import FioRunner


class TestFioRunnerMalformedJobs(unittest.TestCase):
    def _make_runner(self):
        runner = FioRunner.__new__(FioRunner)
        runner.fio_path = "/usr/local/bin/fio"
        return runner

    def test_calculate_summary_handles_malformed_job_entries(self):
        runner = self._make_runner()
        jobs = [
            None,
            "not-a-dict",
            {},
            {"read": None, "write": "invalid", "job_runtime": 500},
            {
                "read": {"iops": 120, "bw": 2048, "lat_ns": {"mean": 2_000_000}},
                "write": {"iops": 80, "bw": 0, "bw_bytes": 4096, "lat_ns": {"mean": 4_000_000}},
                "job_runtime": 1000,
            },
        ]

        summary = runner._calculate_summary(jobs)

        self.assertEqual(summary["total_read_iops"], 120)
        self.assertEqual(summary["total_write_iops"], 80)
        self.assertEqual(summary["total_read_bw"], 2048)
        self.assertAlmostEqual(summary["total_write_bw"], 4.0)
        self.assertEqual(summary["total_runtime"], 1000)
        self.assertAlmostEqual(summary["avg_read_latency"], 2.0)
        self.assertAlmostEqual(summary["avg_write_latency"], 4.0)

    def test_calculate_summary_valid_jobs_unchanged(self):
        runner = self._make_runner()
        jobs = [
            {
                "read": {"iops": 100, "bw": 1024, "lat_ns": {"mean": 1_000_000}},
                "write": {"iops": 50, "bw": 512, "lat_ns": {"mean": 3_000_000}},
                "job_runtime": 2000,
            },
        ]

        summary = runner._calculate_summary(jobs)

        self.assertEqual(summary["total_read_iops"], 100)
        self.assertEqual(summary["total_write_iops"], 50)
        self.assertEqual(summary["total_read_bw"], 1024)
        self.assertEqual(summary["total_write_bw"], 512)
        self.assertEqual(summary["total_runtime"], 2000)
        self.assertAlmostEqual(summary["avg_read_latency"], 1.0)
        self.assertAlmostEqual(summary["avg_write_latency"], 3.0)


if __name__ == "__main__":
    unittest.main()
