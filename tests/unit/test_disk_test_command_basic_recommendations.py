"""Regression tests for DiskTestCommand._generate_basic_recommendations edge cases."""

import unittest

from diskbench.commands.test import DiskTestCommand


class TestDiskTestCommandBasicRecommendations(unittest.TestCase):
    """Verify _generate_basic_recommendations handles None and non-dict inputs safely."""

    def setUp(self):
        self.cmd = DiskTestCommand.__new__(DiskTestCommand)

    def test_none_analysis_does_not_crash(self):
        recs = self.cmd._generate_basic_recommendations(None)
        self.assertIsInstance(recs, list)
        self.assertTrue(any('Poor disk performance' in r for r in recs))

    def test_non_dict_analysis_does_not_crash(self):
        for bad_input in ('excellent', 123, ['good']):
            recs = self.cmd._generate_basic_recommendations(bad_input)
            self.assertIsInstance(recs, list)
            self.assertTrue(any('Poor disk performance' in r for r in recs))

    def test_empty_dict_falls_back_to_poor(self):
        recs = self.cmd._generate_basic_recommendations({})
        self.assertTrue(any('Poor disk performance' in r for r in recs))

    def test_valid_analysis_backward_compatibility(self):
        exc = self.cmd._generate_basic_recommendations({'performance_class': 'excellent'})
        self.assertTrue(any('Excellent disk performance' in r for r in exc))

        good = self.cmd._generate_basic_recommendations({'performance_class': 'good'})
        self.assertTrue(any('Good disk performance' in r for r in good))

        fair = self.cmd._generate_basic_recommendations({'performance_class': 'fair'})
        self.assertTrue(any('Fair disk performance' in r for r in fair))

        poor = self.cmd._generate_basic_recommendations({'performance_class': 'poor'})
        self.assertTrue(any('Poor disk performance' in r for r in poor))


if __name__ == '__main__':
    unittest.main()
