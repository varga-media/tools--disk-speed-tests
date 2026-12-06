"""Regression tests for fio's binary and decimal size suffixes."""

import unittest

from diskbench.core.fio_config import validate_job_file


class FioConfigSizeUnitRegressionTest(unittest.TestCase):
    def test_kib_uses_binary_multiplier(self):
        self.assertEqual(validate_job_file("[job]\nsize=1KiB\n"), 1024)

    def test_kb_uses_decimal_multiplier(self):
        self.assertEqual(validate_job_file("[job]\nsize=1KB\n"), 1000)

    def test_short_k_suffix_remains_binary(self):
        self.assertEqual(validate_job_file("[job]\nsize=1K\n"), 1024)


if __name__ == "__main__":
    unittest.main()
