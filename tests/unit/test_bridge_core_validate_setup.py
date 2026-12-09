"""Regression tests for DiskBenchBridgeCore.validate_setup() input validation."""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

BRIDGE_DIR = Path(__file__).resolve().parents[2] / "bridge-server"
if str(BRIDGE_DIR) not in sys.path:
    sys.path.insert(0, str(BRIDGE_DIR))

import server as bridge


class TestValidateSetupInputValidation(unittest.TestCase):
    def test_validate_setup_rejects_non_dict_command_result(self):
        b = bridge.DiskBenchBridge()
        for raw_result in (["unexpected"], "plain-text", 123, None):
            with self.subTest(raw_result=raw_result):
                with patch.object(b, "execute_diskbench_command", return_value=raw_result):
                    res = b.validate_setup()
                self.assertEqual(
                    res,
                    {"success": False, "error": "Invalid validation result format"},
                )

    def test_validate_setup_rejects_non_dict_or_empty_checks(self):
        b = bridge.DiskBenchBridge()
        for raw_result in (
            {"checks": ["fio_ok"]},
            {"checks": "ok"},
            {"checks": True},
            {"checks": {}},
        ):
            with self.subTest(raw_result=raw_result):
                with patch.object(b, "execute_diskbench_command", return_value=raw_result):
                    res = b.validate_setup()
                self.assertEqual(
                    res,
                    {"success": False, "error": "Invalid validation result format"},
                )

    def test_validate_setup_rejects_non_dict_check_entry(self):
        b = bridge.DiskBenchBridge()
        with patch.object(
            b,
            "execute_diskbench_command",
            return_value={"checks": {"fio_availability": None}},
        ):
            res = b.validate_setup()
        self.assertEqual(
            res,
            {"success": False, "error": "Invalid validation result format"},
        )

    def test_validate_setup_propagates_command_failure_dict(self):
        b = bridge.DiskBenchBridge()
        failure = {"success": False, "error": "diskbench failed"}
        with patch.object(b, "execute_diskbench_command", return_value=failure):
            res = b.validate_setup()
        self.assertEqual(res, failure)

    def test_validate_setup_valid_checks_backward_compatible(self):
        b = bridge.DiskBenchBridge()
        payload = {
            "overall_status": "passed",
            "checks": {
                "fio_availability": {"passed": True, "message": "FIO available"},
                "disk_access": {"passed": False, "message": "No writable disk"},
            },
        }
        with patch.object(b, "execute_diskbench_command", return_value=payload):
            res = b.validate_setup()
        self.assertEqual(
            res,
            {
                "success": True,
                "overall_status": "passed",
                "tests": [
                    {"name": "Fio Availability", "passed": True, "result": "FIO available"},
                    {"name": "Disk Access", "passed": False, "result": "No writable disk"},
                ],
            },
        )


if __name__ == "__main__":
    unittest.main()
