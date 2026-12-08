"""Regression tests for FioRunner._extract_io_stats defensive type handling."""

import unittest

from diskbench.core.fio_runner import FioRunner


class TestFioExtractIoStatsRegression(unittest.TestCase):
    """Ensure _extract_io_stats handles non-dict inputs and non-numeric bw_bytes safely."""

    def setUp(self):
        self.runner = FioRunner()

    def test_extract_io_stats_none_or_non_dict_returns_zero_defaults(self):
        for bad_input in (None, [], "invalid"):
            stats = self.runner._extract_io_stats(bad_input)
            self.assertEqual(stats["bw"], 0)
            self.assertEqual(stats["bw_bytes"], 0)
            self.assertEqual(stats["iops"], 0)

    def test_extract_io_stats_non_numeric_and_bool_bw_bytes_do_not_crash(self):
        stats_str = self.runner._extract_io_stats({"bw": 0, "bw_bytes": "N/A"})
        self.assertEqual(stats_str["bw"], 0)

        stats_bool = self.runner._extract_io_stats({"bw": 0, "bw_bytes": True})
        self.assertEqual(stats_bool["bw"], 0)

    def test_process_fio_results_with_malformed_bw_bytes_succeeds(self):
        fio_data = {
            "jobs": [{
                "job_runtime": 1000,
                "read": {"iops": 100.0, "bw": 0, "bw_bytes": "invalid", "lat_ns": {"mean": 10000}},
                "write": {"iops": 50.0, "bw": 256, "bw_bytes": 262144, "lat_ns": {"mean": 20000}},
            }]
        }
        processed = self.runner._process_fio_results(fio_data)
        self.assertNotIn("error", processed)
        self.assertEqual(processed["summary"]["total_read_bw"], 0)
        self.assertEqual(processed["summary"]["total_write_bw"], 256)

    def test_extract_io_stats_valid_inputs_backward_compatible(self):
        # Fallback from bw_bytes to KiB/s when bw is absent/0
        fallback = self.runner._extract_io_stats({"bw_bytes": 2097152, "iops": 512.0})
        self.assertEqual(fallback["bw"], 2048.0)
        self.assertEqual(fallback["bw_bytes"], 2097152)
        self.assertEqual(fallback["iops"], 512.0)

        # Prefer explicit bw when both bw and bw_bytes are present
        preferred = self.runner._extract_io_stats({"bw": 1024, "bw_bytes": 2097152})
        self.assertEqual(preferred["bw"], 1024)
        self.assertEqual(preferred["bw_bytes"], 2097152)


if __name__ == "__main__":
    unittest.main()
