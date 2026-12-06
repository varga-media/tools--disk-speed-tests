import unittest

from diskbench.core.qlab_patterns import QLabTestPatterns, TestId


class TestQLabPatternsGetTestConfig(unittest.TestCase):
    def setUp(self):
        self.patterns = QLabTestPatterns()

    def test_unhashable_list_test_id_raises_key_error(self):
        with self.assertRaises(KeyError):
            self.patterns.get_test_config([])

    def test_unhashable_dict_test_id_raises_key_error(self):
        with self.assertRaises(KeyError):
            self.patterns.get_test_config({})

    def test_none_test_id_raises_key_error(self):
        with self.assertRaises(KeyError):
            self.patterns.get_test_config(None)

    def test_valid_enum_test_id_returns_config(self):
        config = self.patterns.get_test_config(TestId.QUICK_MAX_MIX)
        self.assertEqual(config['name'], 'Quick Max Mix Test')
        self.assertEqual(config['duration'], 300)
        self.assertIn('${TEST_FILE}', config['fio_config'])

    def test_valid_enum_with_disk_and_size_substitutes_placeholders(self):
        config = self.patterns.get_test_config(
            TestId.QUICK_MAX_MIX, disk_path='/Volumes/TestDisk', test_size_gb=10
        )
        self.assertIn('filename=benchmark.dat', config['fio_config'])
        self.assertIn('size=10G', config['fio_config'])

    def test_valid_legacy_string_test_id_returns_config(self):
        config = self.patterns.get_test_config('quick_max_mix')
        self.assertEqual(config['name'], 'Quick Max Mix Test')

    def test_invalid_legacy_string_raises_value_error(self):
        with self.assertRaises(ValueError):
            self.patterns.get_test_config('unknown_pattern')


if __name__ == '__main__':
    unittest.main()
