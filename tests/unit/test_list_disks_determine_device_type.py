"""Regression tests for ListDisksCommand._determine_device_type edge cases."""

import unittest

from diskbench.commands.list_disks import ListDisksCommand


class TestListDisksDetermineDeviceType(unittest.TestCase):
    def setUp(self):
        self.cmd = ListDisksCommand()

    def test_non_dict_or_none_info_returns_hdd(self):
        self.assertEqual(self.cmd._determine_device_type(None), "HDD")
        self.assertEqual(self.cmd._determine_device_type("not-a-dict"), "HDD")

    def test_none_or_non_string_media_type_does_not_crash(self):
        for bad_val in (None, 123, ["ssd"]):
            with self.subTest(media_type=bad_val):
                self.assertEqual(
                    self.cmd._determine_device_type(
                        {"Media Type": bad_val, "Device Location": "External"}
                    ),
                    "External",
                )

    def test_none_or_non_string_device_name_does_not_crash(self):
        for bad_val in (None, 42, ["ssd"]):
            with self.subTest(device_name=bad_val):
                self.assertEqual(
                    self.cmd._determine_device_type(
                        {"Device / Media Name": bad_val, "Device Location": "External"}
                    ),
                    "External",
                )

    def test_none_or_non_string_device_location_does_not_crash(self):
        for bad_val in (None, 99, ["external"]):
            with self.subTest(device_location=bad_val):
                self.assertEqual(
                    self.cmd._determine_device_type(
                        {"Media Type": "Generic", "Device Location": bad_val}
                    ),
                    "HDD",
                )

    def test_valid_device_info_backward_compatibility(self):
        self.assertEqual(
            self.cmd._determine_device_type({"Media Type": "SSD"}),
            "SSD",
        )
        self.assertEqual(
            self.cmd._determine_device_type({"Media Type": "Apple Flash Storage"}),
            "SSD",
        )
        self.assertEqual(
            self.cmd._determine_device_type({"Device / Media Name": "Samsung SSD 980"}),
            "SSD",
        )
        self.assertEqual(
            self.cmd._determine_device_type(
                {"Media Type": "Generic", "Device Location": "External"}
            ),
            "External",
        )
        self.assertEqual(
            self.cmd._determine_device_type(
                {"Media Type": "Generic", "Device Location": "Internal"}
            ),
            "HDD",
        )
        self.assertEqual(self.cmd._determine_device_type({}), "HDD")


if __name__ == "__main__":
    unittest.main()
