import unittest
from types import SimpleNamespace
from unittest.mock import patch

from diskbench.utils import system_info


class TestMemoryInfoVmPageSize(unittest.TestCase):
    @patch.object(system_info.subprocess, 'run')
    def test_uses_page_size_reported_by_vm_stat(self, run):
        run.return_value = SimpleNamespace(
            returncode=0,
            stdout=(
                'Mach Virtual Memory Statistics: (page size of 16384 bytes)\n'
                'Pages free:                              1.\n'
                'Pages active:                            2.\n'
                'Pages inactive:                          3.\n'
                'Pages wired down:                        4.\n'
            ),
        )

        info = system_info.get_memory_info()

        self.assertEqual(info['available'], 16_384)
        self.assertEqual(info['used'], 9 * 16_384)
        self.assertEqual(info['total'], 10 * 16_384)
        self.assertIsNone(info['error'])

    @patch.object(system_info.subprocess, 'run')
    def test_keeps_legacy_default_when_page_size_is_absent(self, run):
        run.return_value = SimpleNamespace(
            returncode=0,
            stdout=(
                'Mach Virtual Memory Statistics:\n'
                'Pages free:                              1.\n'
                'Pages active:                            2.\n'
                'Pages inactive:                          3.\n'
                'Pages wired down:                        4.\n'
            ),
        )

        info = system_info.get_memory_info()

        self.assertEqual(info['available'], 4_096)
        self.assertEqual(info['used'], 9 * 4_096)
        self.assertEqual(info['total'], 10 * 4_096)
        self.assertIsNone(info['error'])


if __name__ == '__main__':
    unittest.main()
