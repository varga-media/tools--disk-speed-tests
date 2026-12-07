import json
import tempfile
import unittest

from diskbench.core.state_manager import StateManager


class DeepJsonStateFieldTest(unittest.TestCase):
    def test_deeply_nested_json_is_treated_as_corrupt_field(self):
        manager = StateManager(tempfile.mktemp(suffix=".db"))
        raw = "[" * 100000 + "0" + "]" * 100000

        self.assertIsNone(manager._parse_json_field(raw, "result_json", "test-1"))

    def test_valid_json_field_still_parses(self):
        manager = StateManager(tempfile.mktemp(suffix=".db"))

        self.assertEqual(
            manager._parse_json_field('{"read": 12}', "result_json", "test-2"),
            {"read": 12},
        )


if __name__ == "__main__":
    unittest.main()
