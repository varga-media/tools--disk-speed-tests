"""Regression tests for ListDisksCommand handling non-string disk names during execute/sort."""

import unittest
from unittest.mock import patch

from diskbench.commands.list_disks import ListDisksCommand


class TestListDisksExecuteSortNoneName(unittest.TestCase):
    def setUp(self):
        self.cmd = ListDisksCommand()

    def test_execute_does_not_fail_when_disk_name_is_none(self):
        mock_disk_info = {
            "disks": [
                {
                    "name": None,
                    "mount_point": "/Volumes/Alpha",
                    "size": 100 * 1024**3,
                    "free_space": 50 * 1024**3,
                    "file_system": "APFS",
                    "writable": True,
                    "removable": True,
                },
                {
                    "name": "USB Drive",
                    "mount_point": "/Volumes/USB",
                    "size": 64 * 1024**3,
                    "free_space": 32 * 1024**3,
                    "file_system": "ExFAT",
                    "writable": True,
                    "removable": True,
                },
            ],
            "error": None,
        }

        with patch("diskbench.commands.list_disks.get_disk_info", return_value=mock_disk_info), \
             patch.object(self.cmd, "_get_device_path", return_value="/dev/disk2s1"):
            result = self.cmd.execute()

        self.assertIsNotNone(result)
        self.assertEqual(result["count"], 2)
        self.assertEqual([d["name"] for d in result["disks"]], ["USB Drive", "Unknown"])

    def test_execute_does_not_fail_when_disk_name_is_non_string(self):
        mock_disk_info = {
            "disks": [
                {
                    "name": 123,
                    "mount_point": "/Volumes/Num",
                    "size": 100 * 1024**3,
                    "free_space": 50 * 1024**3,
                    "writable": True,
                    "removable": True,
                },
                {
                    "name": "Backup",
                    "mount_point": "/Volumes/Backup",
                    "size": 200 * 1024**3,
                    "free_space": 100 * 1024**3,
                    "writable": True,
                    "removable": True,
                },
            ],
            "error": None,
        }

        with patch("diskbench.commands.list_disks.get_disk_info", return_value=mock_disk_info), \
             patch.object(self.cmd, "_get_device_path", return_value="/dev/disk3s1"):
            result = self.cmd.execute()

        self.assertIsNotNone(result)
        self.assertEqual(result["count"], 2)
        self.assertEqual([d["name"] for d in result["disks"]], ["Backup", "Unknown"])

    def test_enhance_disk_info_normalizes_missing_or_non_string_name(self):
        with patch.object(self.cmd, "_get_device_path", return_value="/dev/disk2s1"):
            self.assertEqual(
                self.cmd._enhance_disk_info({"mount_point": "/Volumes/A"})["name"],
                "Unknown",
            )
            self.assertEqual(
                self.cmd._enhance_disk_info({"name": None, "mount_point": "/Volumes/A"})["name"],
                "Unknown",
            )
            self.assertEqual(
                self.cmd._enhance_disk_info({"name": 42, "mount_point": "/Volumes/A"})["name"],
                "Unknown",
            )
            self.assertEqual(
                self.cmd._enhance_disk_info({"name": "", "mount_point": "/Volumes/A"})["name"],
                "",
            )
            self.assertEqual(
                self.cmd._enhance_disk_info({"name": "Macintosh HD", "mount_point": "/"})["name"],
                "Macintosh HD",
            )

    def test_execute_valid_disks_backward_compatibility(self):
        mock_disk_info = {
            "disks": [
                {
                    "name": "Zebra External",
                    "mount_point": "/Volumes/Zebra",
                    "size": 500 * 1024**3,
                    "free_space": 200 * 1024**3,
                    "file_system": "APFS",
                    "writable": True,
                    "removable": True,
                },
                {
                    "name": "Alpha External",
                    "mount_point": "/Volumes/Alpha",
                    "size": 500 * 1024**3,
                    "free_space": 200 * 1024**3,
                    "file_system": "APFS",
                    "writable": True,
                    "removable": True,
                },
                {
                    "name": "Macintosh HD",
                    "mount_point": "/",
                    "size": 1000 * 1024**3,
                    "free_space": 400 * 1024**3,
                    "file_system": "APFS",
                    "writable": True,
                    "removable": False,
                },
            ],
            "error": None,
        }

        with patch("diskbench.commands.list_disks.get_disk_info", return_value=mock_disk_info), \
             patch.object(self.cmd, "_get_device_path", return_value="/dev/disk1s1"):
            result = self.cmd.execute()

        self.assertIsNotNone(result)
        self.assertEqual(result["count"], 3)
        self.assertEqual(
            [(d["type"], d["name"]) for d in result["disks"]],
            [
                ("External", "Alpha External"),
                ("External", "Zebra External"),
                ("SSD", "Macintosh HD"),
            ],
        )


if __name__ == "__main__":
    unittest.main()
