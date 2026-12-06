import json
import unittest
from unittest.mock import patch

from diskbench.utils import system_info


class TestEmptyMacHardwareData(unittest.TestCase):
    def _get_info(self, hardware_entries):
        def fake_run(cmd, capture_output, text, timeout):
            if cmd == ['sw_vers']:
                return type('Result', (), {'returncode': 1, 'stdout': ''})()
            if cmd == ['system_profiler', 'SPHardwareDataType', '-json']:
                payload = json.dumps({'SPHardwareDataType': hardware_entries})
                return type('Result', (), {'returncode': 0, 'stdout': payload})()
            raise AssertionError(f'Unexpected command: {cmd}')

        with patch.object(system_info.platform, 'system', return_value='Darwin'), \
             patch.object(system_info.platform, 'version', return_value='test-version'), \
             patch.object(system_info.platform, 'release', return_value='test-release'), \
             patch.object(system_info.platform, 'machine', return_value='arm64'), \
             patch.object(system_info.platform, 'processor', return_value='Apple'), \
             patch.object(system_info.platform, 'python_version', return_value='3.12.2'), \
             patch.object(system_info.platform, 'node', return_value='test-host'), \
             patch.object(system_info.subprocess, 'run', side_effect=fake_run):
            return system_info.get_system_info()

    def test_empty_hardware_array_does_not_crash(self):
        info = self._get_info([])

        self.assertNotIn('hardware_info', info)

    def test_nonempty_hardware_array_keeps_existing_fields(self):
        info = self._get_info([{'machine_name': 'Test Mac', 'machine_model': 'Mac1,1'}])

        self.assertEqual(info['hardware_info']['model_name'], 'Test Mac')
        self.assertEqual(info['hardware_info']['model_identifier'], 'Mac1,1')


if __name__ == '__main__':
    unittest.main()
