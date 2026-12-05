"""Regression tests for bridge-server/bridge_status.py hardening (Wave 55)."""

from datetime import datetime, timedelta
import sys
from pathlib import Path

import pytest

BRIDGE_DIR = Path(__file__).resolve().parents[2] / "bridge-server"
if str(BRIDGE_DIR) not in sys.path:
    sys.path.insert(0, str(BRIDGE_DIR))

from bridge_status import BridgeStatusMixin


class _DummyBridge(BridgeStatusMixin):
    def __init__(self, running_tests=None):
        self.running_tests = {} if running_tests is None else running_tests

    def cleanup_fio_processes(self, test_id=None):
        return []

    def _save_persistent_state(self):
        pass


class TestStatusAndCleanupTestIdAndClockHardening:
    @pytest.mark.parametrize("bad_id", [["t1"], {"id": "t1"}, None, ""])
    def test_cleanup_background_test_rejects_invalid_or_unhashable_test_id(self, bad_id):
        bridge = _DummyBridge()
        res = bridge.cleanup_background_test(bad_id)
        assert res["success"] is False
        assert res["error"] == "Invalid test_id"

    @pytest.mark.parametrize("bad_id", [["t1"], {"id": "t1"}])
    def test_get_test_status_rejects_unhashable_test_id_without_crashing(self, bad_id):
        bridge = _DummyBridge()
        res = bridge.get_test_status(bad_id)
        assert res == {"success": False, "error": "Test not found"}

    def test_get_test_status_handles_corrupted_non_dict_entry(self):
        bridge = _DummyBridge({"t1": "corrupted"})
        res = bridge.get_test_status("t1")
        assert res["success"] is False
        assert "Corrupted" in res["error"]

    def test_get_test_status_handles_missing_status_field(self):
        bridge = _DummyBridge({"t1": {"start_time": datetime.now().isoformat()}})
        res = bridge.get_test_status("t1")
        assert res["success"] is True
        assert res["test_info"]["start_time"]

    @pytest.mark.parametrize("bad_start", [None, "not-a-timestamp"])
    def test_get_test_status_handles_missing_or_invalid_start_time(self, bad_start):
        bridge = _DummyBridge({"t1": {"status": "running", "start_time": bad_start}})
        res = bridge.get_test_status("t1")
        assert res["success"] is True
        assert res["test_info"]["elapsed_time"] == 0.0
        assert res["test_info"]["progress"] == 0.0

    def test_get_test_status_clamps_future_start_time_clock_skew_to_zero(self):
        future = (datetime.now() + timedelta(seconds=300)).isoformat()
        bridge = _DummyBridge({"t1": {"status": "running", "start_time": future}})
        res = bridge.get_test_status("t1")
        assert res["success"] is True
        assert res["test_info"]["elapsed_time"] == 0.0
        assert res["test_info"]["progress"] == 0.0


class TestCorruptedRunningTestsStateHardening:
    def test_get_background_tests_status_handles_none_params_and_non_dict_entries(self):
        bridge = _DummyBridge({
            "bad": "corrupted",
            "t1": {"status": "disconnected", "params": None},
        })
        res = bridge.get_background_tests_status()
        assert res["success"] is True
        assert res["count"] == 1
        assert res["background_tests"][0]["test_id"] == "t1"
        assert res["background_tests"][0]["disk_path"] is None

    def test_get_current_test_skips_non_dict_entries_without_crashing(self):
        bridge = _DummyBridge({"bad": None, "other": 123})
        res = bridge.get_current_test()
        assert res == {"success": True, "test_running": False}

    def test_cleanup_all_background_tests_skips_non_dict_entries(self):
        bridge = _DummyBridge({"bad": "corrupted", "t1": {"status": "disconnected"}})
        res = bridge.cleanup_all_background_tests()
        assert res["success"] is True
        assert res["cleaned_tests"] == ["t1"]


class TestMetricHelperNonStringTestTypeHardening:
    @pytest.mark.parametrize("bad_type", [["quick_max_speed"], {"type": "show"}])
    def test_estimate_duration_handles_unhashable_test_type(self, bad_type):
        assert BridgeStatusMixin._estimate_duration(bad_type) == 60

    @pytest.mark.parametrize("bad_type", [None, 123, ["show"]])
    def test_get_live_test_metrics_handles_non_string_test_type(self, bad_type):
        bridge = _DummyBridge()
        metrics = bridge._get_live_test_metrics("t1", bad_type, 10.0)
        assert metrics["status"] == "running_test"

    @pytest.mark.parametrize("bad_type", [["prores_422_real"], {"type": "prores"}])
    def test_get_qlab_performance_analysis_handles_unhashable_test_type(self, bad_type):
        bridge = _DummyBridge()
        analysis = bridge._get_qlab_performance_analysis("t1", bad_type, 10.0)
        assert analysis["requirement_name"] == "Basic"
