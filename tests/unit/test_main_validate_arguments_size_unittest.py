"""Regression tests for validate_arguments size validation in diskbench.main."""

import argparse
import unittest

from diskbench.main import validate_arguments


def _make_args(size):
    return argparse.Namespace(
        test=None,
        custom_config=None,
        disk=None,
        output=None,
        size=size,
    )


class TestValidateArgumentsSize(unittest.TestCase):
    """Ensure validate_arguments rejects non-integer, boolean, and out-of-range sizes without crashing."""

    def test_none_size_returns_validation_error(self):
        errors = validate_arguments(_make_args(None))
        self.assertEqual(errors, ["Test size must be between 1 and 1000 GB"])

    def test_string_size_returns_validation_error(self):
        errors = validate_arguments(_make_args("10"))
        self.assertEqual(errors, ["Test size must be between 1 and 1000 GB"])

    def test_bool_size_returns_validation_error(self):
        errors = validate_arguments(_make_args(True))
        self.assertEqual(errors, ["Test size must be between 1 and 1000 GB"])

    def test_out_of_range_size_returns_validation_error(self):
        for invalid_size in (0, -5, 1001):
            with self.subTest(size=invalid_size):
                errors = validate_arguments(_make_args(invalid_size))
                self.assertEqual(errors, ["Test size must be between 1 and 1000 GB"])

    def test_valid_integer_sizes_pass(self):
        for valid_size in (1, 10, 1000):
            with self.subTest(size=valid_size):
                errors = validate_arguments(_make_args(valid_size))
                self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
