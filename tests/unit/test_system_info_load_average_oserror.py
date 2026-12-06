import unittest
from unittest.mock import patch

from diskbench.utils import system_info


class TestCpuInfoLoadAverageFailure(unittest.TestCase):
    @patch.object(system_info.subprocess, 'run')
    @patch.object(system_info.os, 'getloadavg', side_effect=OSError('load average unavailable'))
    def test_os_error_from_load_average_is_reported(self, _getloadavg, run):
        run.return_value.returncode = 1
        info = system_info.get_cpu_info()
        self.assertEqual(info['load_average'], [])
        self.assertEqual(info['error'], 'load average unavailable')

    @patch.object(system_info.subprocess, 'run')
    @patch.object(system_info.os, 'getloadavg', return_value=(0.5, 0.25, 0.1))
    def test_valid_load_average_is_preserved(self, getloadavg, run):
        run.return_value.returncode = 1
        info = system_info.get_cpu_info()
        self.assertEqual(info['load_average'], [0.5, 0.25, 0.1])
        self.assertIsNone(info['error'])
