import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from diskbench.utils import system_info


class GetDiskInfoStorageRootShapeTest(unittest.TestCase):
    def test_non_object_storage_root_uses_fallback(self):
        fallback_result = {
            'disks': [{'name': 'Fallback disk', 'mount_point': '/mnt/data'}],
            'error': None,
        }
        for malformed_root in ([], None, 'storage'):
            profiler_result = SimpleNamespace(returncode=0, stdout=json.dumps(malformed_root))
            with patch.object(system_info.subprocess, 'run', return_value=profiler_result), \
                    patch.object(system_info, '_get_disk_info_fallback', return_value=fallback_result) as fallback:
                info = system_info.get_disk_info()

            with self.subTest(root=malformed_root):
                fallback.assert_called_once_with()
                self.assertEqual(info['disks'], fallback_result['disks'])

    def test_valid_storage_object_keeps_existing_result(self):
        payload = {'SPStorageDataType': [{'_name': 'Disk', 'size_in_bytes': 1024}]}
        profiler_result = SimpleNamespace(returncode=0, stdout=json.dumps(payload))
        with patch.object(system_info.subprocess, 'run', return_value=profiler_result):
            info = system_info.get_disk_info()

        self.assertEqual(info['disks'][0]['name'], 'Disk')
        self.assertEqual(info['disks'][0]['size'], 1024)
        self.assertIsNone(info['error'])


if __name__ == '__main__':
    unittest.main()
