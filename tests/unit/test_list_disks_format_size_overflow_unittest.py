import unittest

from diskbench.commands.list_disks import ListDisksCommand


class TestListDisksFormatSizeOverflow(unittest.TestCase):
    def test_format_size_extremely_large_integer_returns_zero_bytes(self):
        self.assertEqual(ListDisksCommand()._format_size(10 ** 400), "0 B")
        self.assertEqual(ListDisksCommand()._format_size(1024), "1.0 KB")


if __name__ == "__main__":
    unittest.main()
