import unittest
from types import SimpleNamespace
from unittest.mock import patch

from diskbench.utils import security


class CheckAvailableSpaceBooleanRequirementTest(unittest.TestCase):
    def test_boolean_requirement_is_rejected(self):
        stats = SimpleNamespace(
            f_bavail=10_000, f_bfree=10_000, f_frsize=1024**2,
            f_flag=0, f_files=100, f_favail=100,
        )
        with patch.object(security.os, "statvfs", return_value=stats):
            self.assertFalse(security.check_available_space("/", True))
            self.assertFalse(security.check_available_space("/", False))

    def test_numeric_requirement_remains_supported(self):
        stats = SimpleNamespace(
            f_bavail=2048, f_bfree=2048, f_frsize=1024**2,
            f_flag=0, f_files=100, f_favail=100,
        )
        with patch.object(security.os, "statvfs", return_value=stats):
            self.assertTrue(security.check_available_space("/", 1))


if __name__ == "__main__":
    unittest.main()
