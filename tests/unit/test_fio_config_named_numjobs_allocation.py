import unittest

from diskbench.core.fio_config import validate_job_file

_TIB = 1024**4


class NamedFileNumjobsAllocationTest(unittest.TestCase):
    """Clones of a job with a fixed filename share one file; size counts once."""

    def test_shared_named_file_is_not_multiplied_by_numjobs(self):
        config = "[job]\nfilename=benchmark.dat\nsize=1M\nnumjobs=2\n"
        self.assertEqual(validate_job_file(config), 1024**2)

    def test_max_numjobs_on_shared_file_stays_within_budget(self):
        config = "[job]\nfilename=benchmark.dat\nsize=8T\nnumjobs=256\n"
        self.assertEqual(validate_job_file(config), 8 * _TIB)

    def test_single_named_file_above_total_cap_is_rejected(self):
        config = "[job]\nfilename=benchmark.dat\nsize=1025T\nnumjobs=1\n"
        with self.assertRaisesRegex(ValueError, "total allocation"):
            validate_job_file(config)

    def test_distinct_named_files_are_summed_against_total_cap(self):
        config = (
            "[a]\nfilename=a.dat\nsize=600T\nnumjobs=4\n"
            "[b]\nfilename=b.dat\nsize=600T\nnumjobs=4\n"
        )
        with self.assertRaisesRegex(ValueError, "total allocation"):
            validate_job_file(config)


if __name__ == "__main__":
    unittest.main()
