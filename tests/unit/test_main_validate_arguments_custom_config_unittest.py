"""Regression tests for validate_arguments custom_config validation in diskbench.main."""

import argparse
import os
import tempfile
import unittest

from diskbench.main import validate_arguments


def _make_args(custom_config, disk, output, size=10):
    return argparse.Namespace(
        test=None,
        custom_config=custom_config,
        disk=disk,
        output=output,
        size=size,
    )


class TestValidateArgumentsCustomConfig(unittest.TestCase):
    """Ensure validate_arguments handles invalid custom_config values without crashing."""

    def test_nul_byte_custom_config_returns_validation_error(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = os.path.join(tmpdir, "out.json")
            errors = validate_arguments(_make_args("bad\x00.fio", tmpdir, output_path))
            self.assertEqual(errors, ["Invalid custom config path: bad\x00.fio"])

    def test_non_string_custom_config_returns_validation_error(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = os.path.join(tmpdir, "out.json")
            for invalid_path in (123, True, ["config.fio"]):
                with self.subTest(custom_config=invalid_path):
                    errors = validate_arguments(_make_args(invalid_path, tmpdir, output_path))
                    self.assertEqual(errors, [f"Invalid custom config path: {invalid_path}"])

    def test_missing_custom_config_file_preserves_not_found_error(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            missing_cfg = os.path.join(tmpdir, "missing.fio")
            output_path = os.path.join(tmpdir, "out.json")
            errors = validate_arguments(_make_args(missing_cfg, tmpdir, output_path))
            self.assertEqual(errors, [f"Custom config file not found: {missing_cfg}"])

    def test_valid_readable_custom_config_passes(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cfg_path = os.path.join(tmpdir, "valid.fio")
            with open(cfg_path, "w", encoding="utf-8") as handle:
                handle.write("[job]\nsize=1M\n")
            output_path = os.path.join(tmpdir, "out.json")
            errors = validate_arguments(_make_args(cfg_path, tmpdir, output_path))
            self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
