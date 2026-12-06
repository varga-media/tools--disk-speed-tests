"""Regression tests for ValidateCommand._check_system_compatibility."""

import unittest
from unittest.mock import patch

from diskbench.commands.validate import ValidateCommand


class TestValidateSystemCompatibility(unittest.TestCase):
    """Verify macOS version parsing in ValidateCommand._check_system_compatibility."""

    def test_single_component_macos_version_passes(self):
        """A single-component macOS version like '15' should not fail unpacking."""
        with patch("diskbench.commands.validate.platform.system", return_value="Darwin"), \
             patch("diskbench.commands.validate.platform.mac_ver", return_value=("15", ("", "", ""), "")):
            result = ValidateCommand()._check_system_compatibility()

        self.assertTrue(result["passed"], msg=f"Unexpected failure: {result}")
        self.assertIn("macOS 15 is compatible", result["message"])

    def test_single_component_old_macos_version_fails_as_too_old(self):
        """A single-component old version like '9' should report too old, not unpack error."""
        with patch("diskbench.commands.validate.platform.system", return_value="Darwin"), \
             patch("diskbench.commands.validate.platform.mac_ver", return_value=("9", ("", "", ""), "")):
            result = ValidateCommand()._check_system_compatibility()

        self.assertFalse(result["passed"])
        self.assertIn("too old", result["message"])

    def test_multi_component_compatible_versions_pass(self):
        """Standard two- and three-component macOS versions >= 10.14 pass."""
        for version in ("10.14", "14.5.1"):
            with self.subTest(version=version):
                with patch("diskbench.commands.validate.platform.system", return_value="Darwin"), \
                     patch("diskbench.commands.validate.platform.mac_ver", return_value=(version, ("", "", ""), "")):
                    result = ValidateCommand()._check_system_compatibility()

                self.assertTrue(result["passed"])
                self.assertIn(f"macOS {version} is compatible", result["message"])

    def test_multi_component_old_version_fails(self):
        """macOS versions older than 10.14 fail with too-old message."""
        with patch("diskbench.commands.validate.platform.system", return_value="Darwin"), \
             patch("diskbench.commands.validate.platform.mac_ver", return_value=("10.13.6", ("", "", ""), "")):
            result = ValidateCommand()._check_system_compatibility()

        self.assertFalse(result["passed"])
        self.assertIn("too old", result["message"])

    def test_empty_or_none_version_on_darwin_passes(self):
        """Empty or None mac_ver string on Darwin keeps existing fallback behavior."""
        for version in ("", None):
            with self.subTest(version=version):
                with patch("diskbench.commands.validate.platform.system", return_value="Darwin"), \
                     patch("diskbench.commands.validate.platform.mac_ver", return_value=(version, ("", "", ""), "")):
                    result = ValidateCommand()._check_system_compatibility()

                self.assertTrue(result["passed"])

    def test_malformed_nonempty_version_fails_cleanly(self):
        """Malformed platform version data is reported as an unsupported version."""
        for version in ("14.beta", 14):
            with self.subTest(version=version):
                with patch("diskbench.commands.validate.platform.system", return_value="Darwin"), \
                     patch("diskbench.commands.validate.platform.mac_ver", return_value=(version, ("", "", ""), "")):
                    result = ValidateCommand()._check_system_compatibility()

                self.assertFalse(result["passed"])
                self.assertEqual(result["message"], f"Invalid macOS version: {version}")

    def test_non_darwin_system_fails(self):
        """Non-macOS systems are rejected."""
        with patch("diskbench.commands.validate.platform.system", return_value="Linux"):
            result = ValidateCommand()._check_system_compatibility()

        self.assertFalse(result["passed"])
        self.assertIn("Unsupported system: Linux", result["message"])


if __name__ == "__main__":
    unittest.main()
