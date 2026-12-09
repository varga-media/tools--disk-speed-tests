import os
import tempfile
import unittest

from diskbench.core.state_manager import StateManager


class StateManagerProcessExistsOverflowTest(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmpdir.cleanup)
        self.manager = StateManager(os.path.join(self._tmpdir.name, "state.db"))

    def test_overflow_pid_returns_false_instead_of_raising(self):
        self.assertFalse(self.manager._process_exists(2**31))
        self.assertFalse(self.manager._process_exists(2**63 - 1))

    def test_invalid_and_non_positive_pids_return_false(self):
        for bad_pid in (None, 0, -1, True, "123"):
            self.assertFalse(self.manager._process_exists(bad_pid))

    def test_current_process_pid_returns_true(self):
        self.assertTrue(self.manager._process_exists(os.getpid()))


if __name__ == "__main__":
    unittest.main()
