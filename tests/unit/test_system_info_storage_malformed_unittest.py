import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from diskbench.utils import system_info


class GetDiskInfoMalformedStorageTest(unittest.TestCase):
    def test_null_storage_entry_is_ignored_and_valid_disk_is_preserved(self):
        payload = {
            'SPStorageDataType': [None, {
                '_name': 'Main Disk',
                'size_in_bytes': 512 * (1024 ** 3),
                'free_space_in_bytes': 256 * (1024 ** 3),
                'mount_point': '/Volumes/Main',
                'file_system': 'APFS',
                'writable': True,
                'removable_media': False,
            }]
        }
        result = SimpleNamespace(returncode=0, stdout=json.dumps(payload))
        with patch.object(system_info.subprocess, 'run', return_value=result):
            info = system_info.get_disk_info()
        self.assertEqual(info['disks'], [{
            'name': 'Main Disk',
            'size': 512 * (1024 ** 3),
            'free_space': 256 * (1024 ** 3),
            'mount_point': '/Volumes/Main',
            'file_system': 'APFS',
            'writable': True,
            'removable': False,
        }])
        self.assertIsNone(info['error'])


if __name__ == '__main__':
    unittest.main()
