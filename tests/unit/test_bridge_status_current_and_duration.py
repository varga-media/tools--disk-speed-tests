"""Regression tests for starting-state current test reporting and custom duration preservation."""

from datetime import datetime, timedelta
import sys
from pathlib import Path

BRIDGE_DIR = Path(__file__).resolve().parents[2] / "bridge-server"
if str(BRIDGE_DIR) not in sys.path:
    sys.path.insert(0, str(BRIDGE_DIR))

from bridge_status import BridgeStatusMixin


class _DummyBridge(BridgeStatusMixin):
    def __init__(self, running_tests=None):
        self.running_tests = {} if running_tests is None else running_tests


def test_get_current_test_reports_starting_test():
    bridge = _DummyBridge({
        "test-start-1": {
            "status": "starting",
            "start_time": datetime.now().isoformat(),
            "diskbench_test_type": "quick_max_speed",
            "estimated_duration": 60,
        }
    })
    res = bridge.get_current_test()
    assert res["success"] is True
    assert res["test_running"] is True
    assert res["test_info"]["status"] == "starting"


def test_get_current_test_happy_path_running_disconnected_and_completed():
    running_bridge = _DummyBridge({
        "test-run-1": {
            "status": "running",
            "start_time": datetime.now().isoformat(),
            "diskbench_test_type": "quick_max_speed",
            "estimated_duration": 60,
        }
    })
    running_res = running_bridge.get_current_test()
    assert running_res["test_running"] is True
    assert running_res["test_info"]["status"] == "running"

    disconnected_bridge = _DummyBridge({
        "test-disc-1": {"status": "disconnected", "diskbench_test_type": "quick_max_speed"}
    })
    assert disconnected_bridge.get_current_test()["test_running"] is True

    completed_bridge = _DummyBridge({
        "test-done-1": {"status": "completed", "diskbench_test_type": "quick_max_speed"}
    })
    assert completed_bridge.get_current_test() == {"success": True, "test_running": False}


def test_get_test_status_preserves_positive_custom_estimated_duration():
    started = (datetime.now() - timedelta(seconds=120)).isoformat()
    bridge = _DummyBridge({
        "test-custom-1": {
            "status": "running",
            "start_time": started,
            "diskbench_test_type": "custom",
            "estimated_duration": 600,
        }
    })
    res = bridge.get_test_status("test-custom-1")
    assert res["success"] is True
    info = res["test_info"]
    assert info["estimated_duration"] == 600
    assert 15.0 <= info["progress"] <= 25.0
    assert 470.0 <= info["remaining_time"] <= 490.0


def test_get_test_status_falls_back_to_estimate_when_stored_duration_missing_or_zero():
    started = (datetime.now() - timedelta(seconds=30)).isoformat()
    bridge = _DummyBridge({
        "test-missing-dur": {
            "status": "running",
            "start_time": started,
            "diskbench_test_type": "thermal_maximum",
        },
        "test-zero-dur": {
            "status": "running",
            "start_time": started,
            "diskbench_test_type": "quick_max_speed",
            "estimated_duration": 0,
        },
        "test-bool-dur": {
            "status": "running",
            "start_time": started,
            "diskbench_test_type": "thermal_maximum",
            "estimated_duration": True,
        },
    })
    assert bridge.get_test_status("test-missing-dur")["test_info"]["estimated_duration"] == 5400
    assert bridge.get_test_status("test-zero-dur")["test_info"]["estimated_duration"] == 60
    assert bridge.get_test_status("test-bool-dur")["test_info"]["estimated_duration"] == 5400
