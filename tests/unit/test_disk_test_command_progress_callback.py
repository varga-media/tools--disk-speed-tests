"""Regression tests for DiskTestCommand._progress_callback edge cases."""

import io
import unittest
from contextlib import redirect_stdout

from diskbench.commands.test import DiskTestCommand


class TestDiskTestCommandProgressCallback(unittest.TestCase):
    """Verify _progress_callback handles None, non-dict, and non-numeric fields."""

    def setUp(self):
        self.cmd = DiskTestCommand.__new__(DiskTestCommand)

    def _capture(self, payload):
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.cmd._progress_callback(payload)
        return buf.getvalue()

    def test_none_and_non_dict_progress_info_do_not_crash(self):
        self.assertEqual(
            self._capture(None),
            "\rProgress: 0.0% | Elapsed: 0.0s | Status: running",
        )
        self.assertEqual(
            self._capture("malformed"),
            "\rProgress: 0.0% | Elapsed: 0.0s | Status: running",
        )

    def test_none_and_non_numeric_fields_do_not_crash(self):
        out = self._capture({
            "progress": None,
            "elapsed_time": "invalid",
            "status": None,
        })
        self.assertEqual(out, "\rProgress: 0.0% | Elapsed: 0.0s | Status: running")

        out_bool = self._capture({
            "progress": True,
            "elapsed_time": False,
            "status": "running",
        })
        self.assertEqual(out_bool, "\rProgress: 0.0% | Elapsed: 0.0s | Status: running")

    def test_overflow_int_and_non_finite_floats_do_not_crash(self):
        out_overflow = self._capture({
            "progress": 10**400,
            "elapsed_time": 10**400,
            "status": "running",
        })
        self.assertEqual(out_overflow, "\rProgress: 0.0% | Elapsed: 0.0s | Status: running")

        out_non_finite = self._capture({
            "progress": float("nan"),
            "elapsed_time": float("inf"),
            "status": "running",
        })
        self.assertEqual(out_non_finite, "\rProgress: 0.0% | Elapsed: 0.0s | Status: running")

    def test_valid_running_progress_backward_compatibility(self):
        out = self._capture({
            "progress": 42.5,
            "elapsed_time": 12.34,
            "status": "running",
        })
        self.assertEqual(out, "\rProgress: 42.5% | Elapsed: 12.3s | Status: running")

    def test_valid_completed_progress_adds_newline(self):
        out = self._capture({
            "progress": 100,
            "elapsed_time": 60,
            "status": "completed",
        })
        self.assertEqual(out, "\rProgress: 100.0% | Elapsed: 60.0s | Status: completed\n")


if __name__ == "__main__":
    unittest.main()
