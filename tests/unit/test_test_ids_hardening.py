"""Regression tests for TestId.from_legacy edge-case handling."""

import unittest

from diskbench.core.test_ids import TestId


class TestTestIdFromLegacyHardening(unittest.TestCase):
    """Ensure TestId.from_legacy raises KeyError for unhashable, None, and empty inputs."""

    def test_unhashable_list_raises_key_error(self):
        with self.assertRaises(KeyError):
            TestId.from_legacy(["quick_max_mix"])

    def test_unhashable_dict_raises_key_error(self):
        with self.assertRaises(KeyError):
            TestId.from_legacy({"id": "quick_max_mix"})

    def test_none_and_empty_string_raise_key_error(self):
        with self.assertRaises(KeyError):
            TestId.from_legacy(None)
        with self.assertRaises(KeyError):
            TestId.from_legacy("")

    def test_valid_canonical_and_legacy_ids_unchanged(self):
        self.assertIs(TestId.from_legacy("quick_max_mix"), TestId.QUICK_MAX_MIX)
        self.assertIs(TestId.from_legacy("quick_max_speed"), TestId.QUICK_MAX_MIX)
        self.assertIs(TestId.from_legacy("qlab_prores_422_show"), TestId.PRORES_422_REAL)
        self.assertIs(TestId.from_legacy(TestId.THERMAL_MAXIMUM), TestId.THERMAL_MAXIMUM)


if __name__ == "__main__":
    unittest.main()
