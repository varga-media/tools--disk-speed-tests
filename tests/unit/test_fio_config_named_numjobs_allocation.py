import unittest

from diskbench.core.fio_config import validate_job_file


class NamedFileNumjobsAllocationTest(unittest.TestCase):
    def test_named_file_allocation_counts_each_worker(self):
        config = "[job]\nfilename=benchmark.dat\nsize=8T\nnumjobs=256\n"
        with self.assertRaisesRegex(ValueError, "total allocation"):
            validate_job_file(config)

    def test_valid_named_file_job_remains_supported(self):
        config = "[job]\nfilename=benchmark.dat\nsize=1M\nnumjobs=2\n"
        self.assertEqual(validate_job_file(config), 2 * 1024**2)


if __name__ == "__main__":
    unittest.main()
