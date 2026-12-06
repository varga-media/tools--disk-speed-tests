"""Regression tests for ListDisksCommand._parse_size edge cases."""

import unittest

from diskbench.commands.list_disks import ListDisksCommand


class TestListDisksParseSize(unittest.TestCase):
    def setUp(self):
        self.cmd = ListDisksCommand()

    def test_parse_size_none_and_non_string_return_zero(self):
        self.assertEqual(self.cmd._parse_size(None), 0)
        self.assertEqual(self.cmd._parse_size(123), 0)

    def test_parse_size_non_finite_and_negative_return_zero(self):
        self.assertEqual(self.cmd._parse_size("inf GB"), 0)
        self.assertEqual(self.cmd._parse_size("nan GB"), 0)
        self.assertEqual(self.cmd._parse_size("-5 GB"), 0)

    def test_parse_size_unknown_unit_returns_zero(self):
        self.assertEqual(self.cmd._parse_size("2 PB"), 0)

    def test_parse_size_valid_and_malformed_inputs(self):
        cases = [
            ("512 B", 512),
            ("2 KB", 2 * 1024),
            ("1.5 MB", int(1.5 * 1024**2)),
            ("500.1 GB", int(500.1 * 1024**3)),
            ("1 TB", 1024**4),
            ("", 0),
            ("invalid", 0),
            ("abc GB", 0),
        ]
        for raw, expected in cases:
            with self.subTest(raw=raw):
                self.assertEqual(self.cmd._parse_size(raw), expected)

    def test_parse_size_overflow_returns_zero(self):
        self.assertEqual(self.cmd._parse_size("1e308 TB"), 0)


if __name__ == "__main__":
    unittest.main()
