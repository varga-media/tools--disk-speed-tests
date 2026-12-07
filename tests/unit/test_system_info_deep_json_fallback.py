import subprocess
import unittest
from unittest.mock import patch

from diskbench.utils import system_info


class SystemInfoDeepJsonFallbackTest(unittest.TestCase):
    def test_get_disk_info_falls_back_when_system_profiler_json_is_too_deep(self):
        too_deep = '{"nested":' * 100000 + '0' + '}' * 100000

        def fake_run(command, **_kwargs):
            if command[0] == 'system_profiler':
                return subprocess.CompletedProcess(command, 0, stdout=too_deep, stderr='')
            raise AssertionError(f'unexpected command: {command!r}')

        with patch.object(system_info.subprocess, 'run', side_effect=fake_run), patch.object(
            system_info, '_get_disk_info_fallback',
            return_value={'disks': [{'mount_point': '/Volumes/Test'}], 'error': None},
        ):
            result = system_info.get_disk_info()

        self.assertEqual(result['disks'], [{'mount_point': '/Volumes/Test'}])
        self.assertIn('Trying fallback', result['error'])

    def test_get_disk_info_falls_back_for_none_or_empty_system_profiler_output(self):
        command = ['system_profiler', 'SPStorageDataType', '-json']
        fallback = {'disks': [{'mount_point': '/Volumes/Test'}], 'error': None}
        for output in (None, ''):
            with self.subTest(output=output), patch.object(
                system_info.subprocess, 'run',
                return_value=subprocess.CompletedProcess(command, 0, stdout=output, stderr=''),
            ), patch.object(system_info, '_get_disk_info_fallback', return_value=fallback):
                result = system_info.get_disk_info()

            self.assertEqual(result['disks'], fallback['disks'])
            self.assertIn('Trying fallback', result['error'])


    def test_get_disk_info_keeps_valid_system_profiler_data(self):
        output = '{"SPStorageDataType": [{"_name": "Disk", "mount_point": "/Volumes/Test"}]}'
        command = ['system_profiler', 'SPStorageDataType', '-json']
        with patch.object(
            system_info.subprocess, 'run',
            return_value=subprocess.CompletedProcess(command, 0, stdout=output, stderr=''),
        ), patch.object(system_info, '_get_disk_info_fallback') as fallback:
            result = system_info.get_disk_info()

        self.assertEqual(result['disks'], [{
            'name': 'Disk', 'size': 0, 'free_space': 0,
            'mount_point': '/Volumes/Test', 'file_system': 'Unknown',
            'writable': False, 'removable': False,
        }])
        self.assertIsNone(result['error'])
        fallback.assert_not_called()

    def test_get_disk_info_falls_back_when_system_profiler_output_is_not_utf8(self):
        command = ['system_profiler', 'SPStorageDataType', '-json']
        fallback_data = {'disks': [{'mount_point': '/Volumes/Test'}], 'error': None}
        decode_error = UnicodeDecodeError('utf-8', b'\xff', 0, 1, 'invalid start byte')
        with patch.object(
            system_info.subprocess, 'run', side_effect=decode_error,
        ), patch.object(
            system_info, '_get_disk_info_fallback', return_value=fallback_data,
        ):
            result = system_info.get_disk_info()

        self.assertEqual(result['disks'], fallback_data['disks'])
        self.assertIn('Trying fallback', result['error'])


if __name__ == '__main__':
    unittest.main()
