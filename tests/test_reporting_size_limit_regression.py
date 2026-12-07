import unittest

from diskbench.utils.reporting import decode_report


class DecodeReportSizeLimitRegressionTests(unittest.TestCase):
    def test_rejects_utf8_content_over_byte_limit(self):
        content = '{"data":"' + ("😀" * (16 * 1024 * 1024 // 4 + 1)) + '"}'
        self.assertLessEqual(len(content), 16 * 1024 * 1024)
        self.assertGreater(len(content.encode("utf-8")), 16 * 1024 * 1024)
        with self.assertRaisesRegex(ValueError, "Benchmark report exceeds maximum allowed size"):
            decode_report(content)

    def test_accepts_valid_utf8_report_within_byte_limit(self):
        self.assertEqual(decode_report('{"jobs":[]}'), {"jobs": []})


if __name__ == "__main__":
    unittest.main()
