import unittest

from diskbench.core.fio_runner import FioRunner


class TestCleanJsonOutputRegression(unittest.TestCase):
    def test_clean_json_output_returns_empty_for_none(self):
        self.assertEqual(FioRunner._clean_json_output(None), "")

    def test_clean_json_output_returns_empty_for_non_string(self):
        self.assertEqual(FioRunner._clean_json_output(b'{"jobs": []}'), "")
        self.assertEqual(FioRunner._clean_json_output(123), "")

    def test_clean_json_output_handles_empty_and_banner_only(self):
        self.assertEqual(FioRunner._clean_json_output(""), "")
        self.assertEqual(
            FioRunner._clean_json_output("fio-3.40\nStarting 1 job\n"),
            "",
        )

    def test_clean_json_output_strips_banners_and_preserves_valid_json(self):
        raw = 'fio-3.40\nStarting 1 job\n{\n  "jobs": []\n}\n'
        cleaned = FioRunner._clean_json_output(raw)
        self.assertEqual(cleaned, '{\n  "jobs": []\n}\n')


if __name__ == "__main__":
    unittest.main()
