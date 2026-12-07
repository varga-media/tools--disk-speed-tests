"""Regression tests for the canonical TestId enum members."""

import unittest

from diskbench.core.test_ids import TestId


class TestTestIdEnumMembers(unittest.TestCase):
    def test_only_canonical_ids_are_enum_members(self):
        self.assertEqual(
            [member.value for member in TestId],
            [
                "quick_max_mix",
                "prores_422_real",
                "prores_422_hq_real",
                "thermal_maximum",
            ],
        )
        self.assertEqual(
            TestId.legacy_aliases["quick_max_speed"], "quick_max_mix"
        )


if __name__ == "__main__":
    unittest.main()
