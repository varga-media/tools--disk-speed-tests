"""Regression tests for FIOExecutionError accepting optional context."""

import unittest

from diskbench.core.exceptions import FIOExecutionError
from diskbench.core.fio_runner import FioRunner


class TestFioExecutionErrorContext(unittest.TestCase):
    """Ensure FIOExecutionError accepts context passed by FioRunner.run_fio_test."""

    def test_run_fio_test_without_fio_binary_raises_fio_execution_error(self):
        runner = FioRunner.__new__(FioRunner)
        runner.fio_path = None

        with self.assertRaises(FIOExecutionError) as ctx:
            runner.run_fio_test("[job]\nsize=1M\n", "/tmp", 10)

        self.assertEqual(str(ctx.exception), "FIO binary not available")
        self.assertIn("fio_path", ctx.exception.context)
        self.assertIsNone(ctx.exception.context["fio_path"])

    def test_fio_execution_error_merges_context_dict(self):
        err = FIOExecutionError(
            "FIO binary not available",
            return_code=127,
            context={"fio_path": "/missing/fio"},
        )
        self.assertEqual(err.context["return_code"], 127)
        self.assertEqual(err.context["fio_path"], "/missing/fio")
        self.assertIsNone(err.context["stdout"])
        self.assertIsNone(err.context["stderr"])

    def test_fio_execution_error_handles_none_and_non_dict_context(self):
        err_none = FIOExecutionError("FIO failed", context=None)
        self.assertEqual(
            err_none.context,
            {"return_code": None, "stdout": None, "stderr": None},
        )

        err_non_dict = FIOExecutionError("FIO failed", context="ignored")
        self.assertEqual(
            err_non_dict.context,
            {"return_code": None, "stdout": None, "stderr": None},
        )

    def test_fio_execution_error_backward_compatible_signature(self):
        err = FIOExecutionError(
            "FIO failed",
            return_code=1,
            stdout="output",
            stderr="error",
        )
        self.assertEqual(str(err), "FIO failed")
        self.assertEqual(
            err.context,
            {"return_code": 1, "stdout": "output", "stderr": "error"},
        )
        self.assertIn("--validate", err.recovery_hint)


if __name__ == "__main__":
    unittest.main()
