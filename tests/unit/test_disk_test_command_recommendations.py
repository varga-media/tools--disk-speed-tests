"""Regression tests for DiskTestCommand._generate_recommendations edge cases."""

import unittest

from diskbench.commands.test import DiskTestCommand


class TestDiskTestCommandRecommendations(unittest.TestCase):
    """Verify _generate_recommendations handles None and non-dict inputs safely."""

    def setUp(self):
        self.cmd = DiskTestCommand.__new__(DiskTestCommand)

    def test_none_analysis_does_not_crash(self):
        recs = self.cmd._generate_recommendations(None)
        self.assertIsInstance(recs, list)
        self.assertTrue(any('Poor performance' in r for r in recs))

    def test_non_dict_analysis_does_not_crash(self):
        for bad_input in ('excellent', 123, ['good']):
            recs = self.cmd._generate_recommendations(bad_input)
            self.assertIsInstance(recs, list)
            self.assertTrue(any('Poor performance' in r for r in recs))

    def test_empty_dict_falls_back_to_poor(self):
        recs = self.cmd._generate_recommendations({})
        self.assertTrue(any('Poor performance' in r for r in recs))

    def test_valid_analysis_backward_compatibility(self):
        exc = self.cmd._generate_recommendations({'overall_performance': 'excellent'})
        self.assertTrue(any('Excellent performance' in r for r in exc))

        good = self.cmd._generate_recommendations({'overall_performance': 'good'})
        self.assertTrue(any('Good performance' in r for r in good))

        fair = self.cmd._generate_recommendations({'overall_performance': 'fair'})
        self.assertTrue(any('Fair performance' in r for r in fair))


if __name__ == '__main__':
    unittest.main()
