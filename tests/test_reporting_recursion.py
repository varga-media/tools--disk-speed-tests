import unittest

from diskbench.utils.reporting import decode_report


class DecodeReportRecursionTests(unittest.TestCase):
    def test_deeply_nested_json_is_rejected_as_invalid_report(self):
        content = "[" * 100000 + "0" + "]" * 100000
        with self.assertRaises(ValueError):
            decode_report(content)

    def test_valid_json_object_remains_accepted(self):
        self.assertEqual(decode_report('{"jobs": []}'), {"jobs": []})


if __name__ == "__main__":
    unittest.main()
