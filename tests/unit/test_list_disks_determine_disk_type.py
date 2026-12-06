"""Regression tests for ListDisksCommand._determine_disk_type edge cases."""

import unittest

from diskbench.commands.list_disks import ListDisksCommand


class TestListDisksDetermineDiskType(unittest.TestCase):
    def setUp(self):
        self.cmd = ListDisksCommand()

    def test_non_dict_or_none_disk_returns_hdd(self):
        self.assertEqual(self.cmd._determine_disk_type(None), "HDD")
        self.assertEqual(self.cmd._determine_disk_type("not-a-dict"), "HDD")

    def test_none_or_non_string_name_does_not_crash(self):
        for bad_name in (None, 123, ["ssd"]):
            with self.subTest(name=bad_name):
                self.assertEqual(
                    self.cmd._determine_disk_type(
                        {"name": bad_name, "mount_point": "/Volumes/USB"}
                    ),
                    "External",
                )

    def test_none_or_non_string_mount_point_does_not_crash(self):
        for bad_mount in (None, 42, ["/Volumes/USB"]):
            with self.subTest(mount_point=bad_mount):
                self.assertEqual(
                    self.cmd._determine_disk_type(
                        {"name": "Internal Drive", "mount_point": bad_mount}
                    ),
                    "HDD",
                )

    def test_valid_disks_backward_compatibility(self):
        self.assertEqual(
            self.cmd._determine_disk_type({"name": "Samsung NVMe SSD", "mount_point": "/Volumes/Fast"}),
            "SSD",
        )
        self.assertEqual(
            self.cmd._determine_disk_type({"name": "Backup Drive", "mount_point": "/Volumes/Backup"}),
            "External",
        )
        self.assertEqual(
            self.cmd._determine_disk_type({"name": "Backup Drive", "mount_point": "/mnt/usb", "removable": True}),
            "External",
        )
        self.assertEqual(
            self.cmd._determine_disk_type({"name": "Studio SMB Share", "mount_point": "/mnt/share"}),
            "Network",
        )
        self.assertEqual(
            self.cmd._determine_disk_type({"name": "NAS", "mount_point": "/Network/Servers/nas"}),
            "Network",
        )
        self.assertEqual(
            self.cmd._determine_disk_type({"name": "Macintosh HD", "mount_point": "/"}),
            "SSD",
        )
        self.assertEqual(
            self.cmd._determine_disk_type({"name": "Archive", "mount_point": "/mnt/archive"}),
            "HDD",
        )


if __name__ == "__main__":
    unittest.main()
