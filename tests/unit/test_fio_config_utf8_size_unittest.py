import unittest

from diskbench.core.fio_config import validate_job_file


class FioConfigUtf8SizeTests(unittest.TestCase):
    def test_rejects_utf8_content_over_byte_limit(self):
        config = "[job]\nsize=1M\n" + "# 😀\n" * 16000
        self.assertLessEqual(len(config), 65_536)
        self.assertGreater(len(config.encode("utf-8")), 65_536)
        with self.assertRaisesRegex(ValueError, "Fio job file exceeds maximum allowed size"):
            validate_job_file(config)

    def test_accepts_valid_ascii_config_at_byte_limit(self):
        config = "[job]\nsize=1M\n#" + "x" * (65_536 - len("[job]\nsize=1M\n#"))
        self.assertEqual(len(config.encode("utf-8")), 65_536)
        self.assertEqual(validate_job_file(config), 1024 * 1024)


if __name__ == "__main__":
    unittest.main()
