"""Regression tests for zero-total virtual/autofs mounts in diskbench.core.health_checks."""

import sys
import types
from types import SimpleNamespace
from unittest.mock import patch

import pytest


HealthStatus = SystemHealthChecker = None


@pytest.fixture(autouse=True)
def load_health_checks_with_psutil_stub():
    global HealthStatus, SystemHealthChecker
    psutil_stub = types.ModuleType("psutil")
    psutil_stub.disk_partitions = lambda: []
    psutil_stub.disk_usage = lambda path: SimpleNamespace(total=0, used=0, free=0)
    with patch.dict(sys.modules, {"psutil": psutil_stub}):
        from diskbench.core.health_checks import HealthStatus, SystemHealthChecker
        globals().update(HealthStatus=HealthStatus, SystemHealthChecker=SystemHealthChecker)
        yield


def test_check_disk_health_skips_zero_total_virtual_mount_without_crashing(monkeypatch):
    checker = SystemHealthChecker()
    partitions = [
        SimpleNamespace(device="map auto_home", mountpoint="/System/Volumes/Data/home", fstype="autofs"),
        SimpleNamespace(device="/dev/disk3s1", mountpoint="/Volumes/ShowSSD", fstype="apfs"),
    ]
    usage_map = {
        "/System/Volumes/Data/home": SimpleNamespace(total=0, used=0, free=0),
        "/Volumes/ShowSSD": SimpleNamespace(total=100 * 1024**3, used=40 * 1024**3, free=60 * 1024**3),
    }

    monkeypatch.setattr("diskbench.core.health_checks.psutil.disk_partitions", lambda: partitions)
    monkeypatch.setattr("diskbench.core.health_checks.psutil.disk_usage", lambda path: usage_map[path])
    monkeypatch.setattr(checker, "_get_smart_data", lambda: None)

    result = checker.check_disk_health()

    assert result.status == HealthStatus.HEALTHY
    assert len(result.details["disks"]) == 1
    assert result.details["disks"][0]["mountpoint"] == "/Volumes/ShowSSD"
    assert result.details["disks"][0]["used_percent"] == pytest.approx(40.0)


def test_check_disk_space_skips_zero_total_virtual_mount_without_crashing(monkeypatch):
    checker = SystemHealthChecker()
    partitions = [
        SimpleNamespace(device="map auto_home", mountpoint="/System/Volumes/Data/home", fstype="autofs"),
        SimpleNamespace(device="/dev/disk3s1", mountpoint="/Volumes/ShowSSD", fstype="apfs"),
    ]
    usage_map = {
        "/System/Volumes/Data/home": SimpleNamespace(total=0, used=0, free=0),
        "/Volumes/ShowSSD": SimpleNamespace(total=100 * 1024**3, used=40 * 1024**3, free=60 * 1024**3),
    }

    monkeypatch.setattr("diskbench.core.health_checks.psutil.disk_partitions", lambda: partitions)
    monkeypatch.setattr("diskbench.core.health_checks.psutil.disk_usage", lambda path: usage_map[path])

    result = checker.check_disk_space()

    assert result.status == HealthStatus.HEALTHY
    assert len(result.details["disks"]) == 1
    assert result.details["disks"][0]["mountpoint"] == "/Volumes/ShowSSD"
    assert result.details["disks"][0]["used_percent"] == pytest.approx(40.0)


def test_check_disk_space_happy_path_reports_critical_volume_when_all_totals_nonzero(monkeypatch):
    checker = SystemHealthChecker()
    partitions = [
        SimpleNamespace(device="/dev/disk3s1", mountpoint="/Volumes/NearlyFull", fstype="apfs"),
        SimpleNamespace(device="/dev/disk4s1", mountpoint="/Volumes/ShowSSD", fstype="apfs"),
    ]
    usage_map = {
        "/Volumes/NearlyFull": SimpleNamespace(total=100 * 1024**3, used=96 * 1024**3, free=4 * 1024**3),
        "/Volumes/ShowSSD": SimpleNamespace(total=100 * 1024**3, used=40 * 1024**3, free=60 * 1024**3),
    }

    monkeypatch.setattr("diskbench.core.health_checks.psutil.disk_partitions", lambda: partitions)
    monkeypatch.setattr("diskbench.core.health_checks.psutil.disk_usage", lambda path: usage_map[path])

    result = checker.check_disk_space()

    assert result.status == HealthStatus.CRITICAL
    assert len(result.details["disks"]) == 2
    assert "/Volumes/NearlyFull" in result.details["critical_disks"][0]
