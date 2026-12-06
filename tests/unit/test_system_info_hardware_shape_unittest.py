import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from diskbench.utils import system_info


class GetSystemInfoHardwareShapeTest(unittest.TestCase):
    def test_non_object_hardware_entry_is_ignored(self):
        hardware = SimpleNamespace(
            returncode=0,
            stdout=json.dumps({"SPHardwareDataType": [None]}),
        )
        def run(command, **_kwargs):
            return hardware if command[0] == "system_profiler" else SimpleNamespace(returncode=1, stdout="")

        with patch.object(system_info.platform, "system", return_value="Darwin"), \
             patch.object(system_info.subprocess, "run", side_effect=run):
            info = system_info.get_system_info()

        self.assertNotIn("hardware_info", info)

    def test_valid_hardware_entry_is_preserved(self):
        hardware = SimpleNamespace(
            returncode=0,
            stdout=json.dumps({"SPHardwareDataType": [{"machine_name": "Test Mac"}]}),
        )
        def run(command, **_kwargs):
            return hardware if command[0] == "system_profiler" else SimpleNamespace(returncode=1, stdout="")

        with patch.object(system_info.platform, "system", return_value="Darwin"), \
             patch.object(system_info.subprocess, "run", side_effect=run):
            info = system_info.get_system_info()

        self.assertEqual(info["hardware_info"]["model_name"], "Test Mac")


if __name__ == "__main__":
    unittest.main()
