import json
import subprocess
import unittest
from unittest.mock import patch

from diskbench.utils import system_info


class SystemInfoDecodeRegressionTest(unittest.TestCase):
    def test_sw_vers_non_utf8_does_not_crash_get_system_info(self):
        def fake_run(cmd, *args, **kwargs):
            if cmd == ['sw_vers']:
                raise UnicodeDecodeError('utf-8', b'\xff', 0, 1, 'invalid start byte')
            return subprocess.CompletedProcess(
                cmd, 0,
                stdout=json.dumps({'SPHardwareDataType': [{'machine_name': 'MacBook Pro'}]}),
                stderr='',
            )

        with patch('diskbench.utils.system_info.platform.system', return_value='Darwin'), \
             patch('diskbench.utils.system_info.subprocess.run', side_effect=fake_run):
            info = system_info.get_system_info()

        self.assertEqual(info['platform'], 'Darwin')
        self.assertNotIn('macos_info', info)
        self.assertEqual(info['hardware_info']['model_name'], 'MacBook Pro')

    def test_system_profiler_non_utf8_or_none_stdout_does_not_crash_get_system_info(self):
        cases = [
            UnicodeDecodeError('utf-8', b'\xff', 0, 1, 'invalid start byte'),
            subprocess.CompletedProcess(['system_profiler', 'SPHardwareDataType', '-json'], 0, stdout=None, stderr=''),
        ]
        for hardware_outcome in cases:
            with self.subTest(outcome=type(hardware_outcome).__name__):
                def fake_run(cmd, *args, **kwargs):
                    if cmd == ['sw_vers']:
                        return subprocess.CompletedProcess(cmd, 0, stdout='ProductName:\tmacOS\nProductVersion:\t14.5\n', stderr='')
                    if isinstance(hardware_outcome, Exception):
                        raise hardware_outcome
                    return hardware_outcome

                with patch('diskbench.utils.system_info.platform.system', return_value='Darwin'), \
                     patch('diskbench.utils.system_info.subprocess.run', side_effect=fake_run):
                    info = system_info.get_system_info()

                self.assertEqual(info['macos_info']['ProductName'], 'macOS')
                self.assertNotIn('hardware_info', info)

    def test_valid_macos_outputs_still_populate_macos_and_hardware_info(self):
        def fake_run(cmd, *args, **kwargs):
            if cmd == ['sw_vers']:
                return subprocess.CompletedProcess(cmd, 0, stdout='ProductName:\tmacOS\nProductVersion:\t14.5\n', stderr='')
            return subprocess.CompletedProcess(
                cmd, 0,
                stdout=json.dumps({'SPHardwareDataType': [{'machine_name': 'Mac Studio', 'physical_memory': '64 GB'}]}),
                stderr='',
            )

        with patch('diskbench.utils.system_info.platform.system', return_value='Darwin'), \
             patch('diskbench.utils.system_info.subprocess.run', side_effect=fake_run):
            info = system_info.get_system_info()

        self.assertEqual(info['macos_info']['ProductVersion'], '14.5')
        self.assertEqual(info['hardware_info']['model_name'], 'Mac Studio')
        self.assertEqual(info['hardware_info']['memory'], '64 GB')


if __name__ == '__main__':
    unittest.main()
