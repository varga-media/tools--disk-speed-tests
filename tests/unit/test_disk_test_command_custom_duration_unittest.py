import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from diskbench.commands.test import DiskTestCommand


class TestExecuteCustomTestEstimatedDuration(unittest.TestCase):
    def _run_custom(self, estimated_duration=None, pass_arg=True):
        cmd = DiskTestCommand()
        captured = {}

        def fake_run_fio_test(cfg, test_dir, est_duration, progress_callback=None):
            captured["estimated_duration"] = est_duration
            return {
                "summary": {
                    "total_read_iops": 1000.0,
                    "total_write_iops": 800.0,
                    "avg_read_latency": 0.5,
                    "avg_write_latency": 0.7,
                    "total_runtime": 1000,
                }
            }

        with tempfile.TemporaryDirectory() as tmpdir:
            config_path = Path(tmpdir) / "custom.fio"
            config_path.write_text("[job]\nfilename=${TEST_FILE}\nsize=${TEST_SIZE}\n", encoding="utf-8")

            with (
                patch("diskbench.commands.test.validate_disk_path", return_value=True),
                patch("diskbench.commands.test.check_available_space", return_value=True),
                patch("diskbench.commands.test.get_system_info", return_value={"platform": "Linux"}),
                patch.object(cmd.fio_runner, "run_fio_test", side_effect=fake_run_fio_test),
            ):
                kwargs = {
                    "disk_path": tmpdir,
                    "config_file": str(config_path),
                    "test_size_gb": 1,
                    "output_file": str(Path(tmpdir) / "out.json"),
                    "show_progress": False,
                    "json_output": True,
                }
                if pass_arg:
                    kwargs["estimated_duration"] = estimated_duration
                result = cmd.execute_custom_test(**kwargs)

        return result, captured

    def test_forwards_positive_estimated_duration(self):
        result, captured = self._run_custom(estimated_duration=120)
        self.assertIsNotNone(result)
        self.assertEqual(captured["estimated_duration"], 120)

    def test_defaults_to_zero_when_omitted(self):
        result, captured = self._run_custom(pass_arg=False)
        self.assertIsNotNone(result)
        self.assertEqual(captured["estimated_duration"], 0)

    def test_invalid_or_non_positive_estimated_duration_falls_back_to_zero(self):
        for invalid in (0, -15, None, True, "60", 12.5):
            with self.subTest(estimated_duration=invalid):
                result, captured = self._run_custom(estimated_duration=invalid)
                self.assertIsNotNone(result)
                self.assertEqual(captured["estimated_duration"], 0)


if __name__ == "__main__":
    unittest.main()
