import unittest
from types import SimpleNamespace
from unittest.mock import patch

from diskbench.utils import system_info


class HardwareRecursionRegressionTest(unittest.TestCase):
    def test_deeply_nested_hardware_json_does_not_abort_system_info(self):
        nested_json = "[" * 100000 + "0" + "]" * 100000

        def run(command, **kwargs):
            if command == ['system_profiler', 'SPHardwareDataType', '-json']:
                return SimpleNamespace(returncode=0, stdout=nested_json)
            return SimpleNamespace(returncode=1, stdout='')

        with patch.object(system_info.platform, 'system', return_value='Darwin'), \
             patch.object(system_info.subprocess, 'run', side_effect=run):
            result = system_info.get_system_info()

        self.assertNotIn('hardware_info', result)
        self.assertEqual(result['platform'], 'Darwin')

    def test_valid_hardware_json_still_populates_hardware_info(self):
        hardware_json = '{"SPHardwareDataType":[{"machine_name":"Mac"}]}'

        def run(command, **kwargs):
            if command == ['system_profiler', 'SPHardwareDataType', '-json']:
                return SimpleNamespace(returncode=0, stdout=hardware_json)
            return SimpleNamespace(returncode=1, stdout='')

        with patch.object(system_info.platform, 'system', return_value='Darwin'), \
             patch.object(system_info.subprocess, 'run', side_effect=run):
            result = system_info.get_system_info()

        self.assertEqual(result['hardware_info']['model_name'], 'Mac')


if __name__ == '__main__':
    unittest.main()
