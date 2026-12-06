"""Regression tests for ListDisksCommand._format_size edge cases."""

import unittest

from diskbench.commands.list_disks import ListDisksCommand


class TestListDisksFormatSize(unittest.TestCase):
    def setUp(self):
        self.cmd = ListDisksCommand()

    def test_format_size_none_bool_and_invalid_types_return_zero_bytes(self):
        self.assertEqual(self.cmd._format_size(None), "0 B")
        self.assertEqual(self.cmd._format_size(True), "0 B")
        self.assertEqual(self.cmd._format_size(False), "0 B")
        self.assertEqual(self.cmd._format_size(""), "0 B")
        self.assertEqual(self.cmd._format_size("invalid"), "0 B")
        self.assertEqual(self.cmd._format_size({}), "0 B")

    def test_format_size_non_finite_and_negative_return_zero_bytes(self):
        self.assertEqual(self.cmd._format_size(float("nan")), "0 B")
        self.assertEqual(self.cmd._format_size(float("inf")), "0 B")
        self.assertEqual(self.cmd._format_size(float("-inf")), "0 B")
        self.assertEqual(self.cmd._format_size(-512), "0 B")

    def test_format_size_valid_inputs_unchanged(self):
        cases = [
            (0, "0 B"),
            (512, "512 B"),
            (1024, "1.0 KB"),
            (1536, "1.5 KB"),
            (1024 ** 2, "1.0 MB"),
            (1024 ** 3, "1.0 GB"),
            (1024 ** 4, "1.0 TB"),
        ]
        for size_bytes, expected in cases:
            with self.subTest(size_bytes=size_bytes):
                self.assertEqual(self.cmd._format_size(size_bytes), expected)


if __name__ == "__main__":
    unittest.main()
