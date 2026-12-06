"""Regression tests for byte-returning PathLike report paths."""

import tempfile
import unittest
from pathlib import Path

from diskbench.utils.reporting import report_target


class BytesPathLike:
    def __fspath__(self):
        return b"report.json"


class ReportTargetPathLikeBytesTests(unittest.TestCase):
    def test_rejects_pathlike_returning_bytes_with_value_error(self):
        with self.assertRaisesRegex(ValueError, "path-like"):
            report_target(BytesPathLike())

    def test_keeps_valid_string_and_path_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            expected = Path(directory) / "report.json"
            self.assertEqual(report_target(str(expected)), expected)
            self.assertEqual(report_target(expected), expected)


if __name__ == "__main__":
    unittest.main()
