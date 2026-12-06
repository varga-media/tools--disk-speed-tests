import unittest

from diskbench.utils.reporting import decode_report


class DecodeReportEncodingTests(unittest.TestCase):
    def test_rejects_non_utf8_json_bytes(self):
        content = '{"jobs": []}'.encode("utf-16")
        with self.assertRaisesRegex(ValueError, "Invalid UTF-8 in JSON report"):
            decode_report(content)

    def test_accepts_utf8_json_bytes(self):
        self.assertEqual(decode_report(b'{"jobs": []}'), {"jobs": []})


if __name__ == "__main__":
    unittest.main()
