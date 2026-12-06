import unittest

from diskbench.utils.reporting import decode_report


class DecodeReportInvalidUtf8BytesTests(unittest.TestCase):
    def test_invalid_utf8_bytes_raise_value_error(self):
        with self.assertRaisesRegex(ValueError, "Invalid UTF-8 in JSON report"):
            decode_report(b'{"jobs": [\xff]}')

    def test_valid_and_empty_bytes_keep_existing_behavior(self):
        self.assertEqual(decode_report(b'{"jobs": []}'), {"jobs": []})
        with self.assertRaises(ValueError):
            decode_report(b"")


if __name__ == "__main__":
    unittest.main()
