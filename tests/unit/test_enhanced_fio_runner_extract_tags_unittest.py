import importlib
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch


def _make_fake_psutil():
    fake = types.ModuleType("psutil")
    fake.cpu_percent = lambda interval=0.1: 10.0
    fake.cpu_count = lambda: 4
    fake.virtual_memory = lambda: types.SimpleNamespace(
        total=16 * 1024**3, available=8 * 1024**3, percent=50.0
    )
    fake.disk_usage = lambda path: types.SimpleNamespace(
        total=100 * 1024**3, used=50 * 1024**3, free=50 * 1024**3, percent=50.0
    )
    return fake


class TestEnhancedFioRunnerExtractTags(unittest.TestCase):
    def _create_runner(self):
        fake_psutil = _make_fake_psutil()
        with patch.dict(sys.modules, {"psutil": fake_psutil}):
            mod = importlib.import_module("diskbench.core.enhanced_fio_runner")
            with patch.object(mod.FioRunner, "__init__", return_value=None):
                return mod.EnhancedFioRunner(
                    enable_monitoring=False,
                    enable_health_checks=False,
                )

    def test_extract_test_tags_handles_none_inputs(self):
        runner = self._create_runner()

        tags_both_none = runner._extract_test_tags(None, None)
        self.assertEqual(tags_both_none["test_directory"], "")
        self.assertEqual(tags_both_none["config_size_bytes"], "0")

        tags_config_none = runner._extract_test_tags(None, "/tmp/bench_dir")
        self.assertEqual(tags_config_none["test_directory"], "bench_dir")
        self.assertEqual(tags_config_none["config_size_bytes"], "0")

        tags_dir_none = runner._extract_test_tags("rw=read\nbs=4k\n", None)
        self.assertEqual(tags_dir_none["test_directory"], "")
        self.assertEqual(tags_dir_none["rw_pattern"], "read")
        self.assertEqual(tags_dir_none["block_size"], "4k")

    def test_extract_test_tags_handles_non_string_inputs(self):
        runner = self._create_runner()

        tags = runner._extract_test_tags(12345, 999)
        self.assertEqual(tags["test_directory"], "")
        self.assertEqual(tags["config_size_bytes"], "0")

    def test_extract_test_tags_preserves_valid_inputs(self):
        runner = self._create_runner()
        config = "[global]\nrw=randread\nbs=1M\nsize=1G\nruntime=30\nnumjobs=4\niodepth=16\n"

        tags_str = runner._extract_test_tags(config, "/Volumes/MediaSSD/bench")
        self.assertEqual(tags_str["test_directory"], "bench")
        self.assertEqual(tags_str["config_size_bytes"], str(len(config)))
        self.assertEqual(tags_str["rw_pattern"], "randread")
        self.assertEqual(tags_str["block_size"], "1M")
        self.assertEqual(tags_str["test_size"], "1G")
        self.assertEqual(tags_str["runtime"], "30")
        self.assertEqual(tags_str["num_jobs"], "4")
        self.assertEqual(tags_str["io_depth"], "16")

        tags_path = runner._extract_test_tags(config, Path("/Volumes/MediaSSD/bench2"))
        self.assertEqual(tags_path["test_directory"], "bench2")
        self.assertEqual(tags_path["config_size_bytes"], str(len(config)))


if __name__ == "__main__":
    unittest.main()
