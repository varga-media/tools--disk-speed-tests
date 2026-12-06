import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from diskbench.utils import system_info


class GetDiskInfoStorageCollectionShapeTest(unittest.TestCase):
    def test_non_list_storage_collection_uses_fallback(self):
        fallback_result = {
            'disks': [{'name': 'Fallback disk', 'mount_point': '/mnt/data'}],
            'error': None,
        }
        for malformed_collection in ({'_name': 'Malformed disk'}, None):
            profiler_result = SimpleNamespace(
                returncode=0,
                stdout=json.dumps({'SPStorageDataType': malformed_collection}),
            )
            with patch.object(system_info.subprocess, 'run', return_value=profiler_result), \
                    patch.object(system_info, '_get_disk_info_fallback', return_value=fallback_result) as fallback:
                info = system_info.get_disk_info()

            with self.subTest(collection=malformed_collection):
                fallback.assert_called_once_with()
                self.assertEqual(info['disks'], fallback_result['disks'])
                self.assertIn('storage entries must be a list', info['error'])

    def test_valid_empty_storage_collection_remains_empty(self):
        profiler_result = SimpleNamespace(
            returncode=0, stdout=json.dumps({'SPStorageDataType': []})
        )
        with patch.object(system_info.subprocess, 'run', return_value=profiler_result), \
                patch.object(system_info, '_get_disk_info_fallback') as fallback:
            info = system_info.get_disk_info()

        fallback.assert_not_called()
        self.assertEqual(info['disks'], [])
        self.assertIsNone(info['error'])

    def test_valid_storage_collection_is_preserved(self):
        payload = {'SPStorageDataType': [{'_name': 'Disk', 'size_in_bytes': 1024}]}
        profiler_result = SimpleNamespace(returncode=0, stdout=json.dumps(payload))
        with patch.object(system_info.subprocess, 'run', return_value=profiler_result), \
                patch.object(system_info, '_get_disk_info_fallback') as fallback:
            info = system_info.get_disk_info()

        fallback.assert_not_called()
        self.assertEqual(info['disks'][0]['name'], 'Disk')
        self.assertEqual(info['disks'][0]['size'], 1024)
        self.assertIsNone(info['error'])


if __name__ == '__main__':
    unittest.main()
