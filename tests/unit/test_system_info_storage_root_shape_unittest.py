import unittest
from types import SimpleNamespace
from unittest.mock import patch

from diskbench.utils import system_info


class GetDiskInfoStorageRootShapeTest(unittest.TestCase):
    def test_non_object_storage_json_falls_back_instead_of_crashing(self):
        malformed = SimpleNamespace(returncode=0, stdout='null')
        fallback = SimpleNamespace(returncode=0, stdout='Filesystem Size Used Avail Capacity Mounted on\n')
        with patch.object(system_info.subprocess, 'run', side_effect=[malformed, fallback]):
            info = system_info.get_disk_info()
        self.assertEqual(info['disks'], [])
        self.assertIsNotNone(info['error'])

    def test_valid_storage_object_keeps_disk_fields(self):
        payload = '{"SPStorageDataType":[{"_name":"Data","size_in_bytes":100,"free_space_in_bytes":40,"mount_point":"/Volumes/Data"}]}'
        result = SimpleNamespace(returncode=0, stdout=payload)
        with patch.object(system_info.subprocess, 'run', return_value=result):
            info = system_info.get_disk_info()
        self.assertEqual(info['disks'][0]['name'], 'Data')
        self.assertEqual(info['disks'][0]['size'], 100)
        self.assertIsNone(info['error'])


if __name__ == '__main__':
    unittest.main()
