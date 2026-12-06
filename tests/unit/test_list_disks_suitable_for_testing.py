"""Regression tests for ListDisksCommand._is_suitable_for_testing edge cases."""

import unittest

from diskbench.commands.list_disks import ListDisksCommand


class TestListDisksSuitableForTesting(unittest.TestCase):
    def setUp(self):
        self.cmd = ListDisksCommand()

    def test_non_dict_or_none_disk_returns_false(self):
        self.assertFalse(self.cmd._is_suitable_for_testing(None))
        self.assertFalse(self.cmd._is_suitable_for_testing("not-a-dict"))

    def test_none_bool_invalid_or_non_finite_free_space_returns_false(self):
        for bad_free_space in (None, True, False, "", "invalid", float("nan"), float("inf"), float("-inf")):
            disk = {
                "writable": True,
                "free_space": bad_free_space,
                "mount_point": "/Volumes/Data",
            }
            with self.subTest(free_space=bad_free_space):
                self.assertFalse(self.cmd._is_suitable_for_testing(disk))

    def test_valid_disks_backward_compatibility(self):
        one_gb = 1024 * 1024 * 1024
        self.assertTrue(
            self.cmd._is_suitable_for_testing(
                {"writable": True, "free_space": one_gb, "mount_point": "/Volumes/Data"}
            )
        )
        self.assertFalse(
            self.cmd._is_suitable_for_testing(
                {"writable": False, "free_space": one_gb * 2, "mount_point": "/Volumes/Data"}
            )
        )
        self.assertFalse(
            self.cmd._is_suitable_for_testing(
                {"writable": True, "free_space": one_gb - 1, "mount_point": "/Volumes/Data"}
            )
        )
        self.assertFalse(
            self.cmd._is_suitable_for_testing(
                {"writable": True, "free_space": one_gb * 2, "mount_point": "/System"}
            )
        )


if __name__ == "__main__":
    unittest.main()
