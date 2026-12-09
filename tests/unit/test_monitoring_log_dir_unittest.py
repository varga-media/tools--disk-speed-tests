import importlib
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch


def _make_fake_psutil():
    fake = types.ModuleType("psutil")
    fake.cpu_percent = lambda interval=0.1: 10.0
    fake.cpu_count = lambda: 4
    fake.cpu_freq = lambda: types.SimpleNamespace(current=2400.0)
    fake.virtual_memory = lambda: types.SimpleNamespace(
        total=16 * 1024**3, available=8 * 1024**3, percent=50.0
    )
    fake.swap_memory = lambda: types.SimpleNamespace(total=0, used=0)
    fake.disk_io_counters = lambda: None
    fake.net_io_counters = lambda: None

    class _FakeProcess:
        pid = 1234

        def memory_info(self):
            return types.SimpleNamespace(rss=64 * 1024**2)

        def cpu_percent(self):
            return 1.0

        def num_threads(self):
            return 2

    fake.Process = _FakeProcess
    return fake


class TestPerformanceMonitorLogDir(unittest.TestCase):
    def _create_monitor(self, log_dir):
        fake_psutil = _make_fake_psutil()
        with patch.dict(sys.modules, {"psutil": fake_psutil}):
            monitoring = importlib.import_module("diskbench.core.monitoring")
            return monitoring.PerformanceMonitor(log_dir=log_dir)

    def test_init_creates_nested_log_dir_when_parents_missing(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            nested_dir = Path(tmpdir) / "nested" / "sub" / "logs"
            self.assertFalse(nested_dir.parent.exists())

            monitor = self._create_monitor(str(nested_dir))

            self.assertTrue(nested_dir.is_dir())
            self.assertEqual(monitor.log_dir, nested_dir)
            self.assertTrue((nested_dir / "diskbench.jsonl").exists())

    def test_init_with_existing_log_dir_backward_compatible(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            existing_dir = Path(tmpdir)
            monitor = self._create_monitor(str(existing_dir))

            self.assertEqual(monitor.log_dir, existing_dir)
            self.assertTrue((existing_dir / "diskbench.jsonl").exists())


if __name__ == "__main__":
    unittest.main()
