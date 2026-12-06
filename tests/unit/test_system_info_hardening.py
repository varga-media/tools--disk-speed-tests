"""Regression tests for macOS IEC suffixes and spaced mount points in diskbench/utils/system_info.py."""

from types import SimpleNamespace

import pytest

from diskbench.utils import system_info


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("2Ti", 2 * (1024 ** 4)),
        ("460Gi", 460 * (1024 ** 3)),
        ("512Mi", 512 * (1024 ** 2)),
        ("4Ki", 4 * 1024),
        ("512Bi", 512),
        ("100B", 100),
    ],
)
def test_parse_size_fallback_supports_macos_iec_and_byte_suffixes(raw, expected):
    assert system_info._parse_size_fallback(raw) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("1T", 1024 ** 4),
        ("1.5G", int(1.5 * (1024 ** 3))),
        ("256M", 256 * (1024 ** 2)),
        ("4096K", 4096 * 1024),
        ("1024", 1024),
        ("invalid", 0),
    ],
)
def test_parse_size_fallback_preserves_plain_suffixes_and_integers(raw, expected):
    assert system_info._parse_size_fallback(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [None, 123, "", "   ", "infG", "-infG", "nanG", "1e309G", "-5G", "-100"],
)
def test_parse_size_fallback_rejects_non_string_non_finite_and_negative_inputs(raw):
    assert system_info._parse_size_fallback(raw) == 0


def test_get_disk_info_fallback_parses_macos_9col_df_with_iec_and_spaced_mount_point(monkeypatch):
    # Authentic macOS `df -h` output has 9 columns (including iused, ifree, %iused).
    df_output = (
        "Filesystem      Size    Used   Avail Capacity iused      ifree %iused  Mounted on\n"
        "/dev/disk3s1s1 460Gi   100Gi   360Gi    22%  426524 3145728000    0%   /\n"
        "/dev/disk3s5   460Gi   200Gi   260Gi    44%  500000 3145728000    0%   /System/Volumes/Data\n"
        "/dev/disk4s1   1.8Ti   500Gi   1.3Ti    28%   12345 1000000000    0%   /Volumes/My Show SSD\n"
    )

    monkeypatch.setattr(
        system_info.subprocess,
        "run",
        lambda cmd, capture_output, text, timeout: SimpleNamespace(returncode=0, stdout=df_output),
    )

    result = system_info._get_disk_info_fallback()
    assert result["error"] is None
    assert len(result["disks"]) == 1
    disk = result["disks"][0]
    assert disk["mount_point"] == "/Volumes/My Show SSD"
    assert disk["name"] == "My Show SSD"
    assert disk["size_bytes"] == int(1.8 * (1024 ** 4))
    assert disk["free_space_bytes"] == int(1.3 * (1024 ** 4))


def test_get_disk_info_fallback_parses_6col_df_with_spaced_mount_point(monkeypatch):
    df_output = (
        "Filesystem   Size   Used  Avail Capacity Mounted\n"
        "/dev/disk2s1  500G   100G   400G    20% /Volumes/Backup Drive\n"
    )

    monkeypatch.setattr(
        system_info.subprocess,
        "run",
        lambda cmd, capture_output, text, timeout: SimpleNamespace(returncode=0, stdout=df_output),
    )

    result = system_info._get_disk_info_fallback()
    assert result["error"] is None
    assert len(result["disks"]) == 1
    disk = result["disks"][0]
    assert disk["mount_point"] == "/Volumes/Backup Drive"
    assert disk["name"] == "Backup Drive"
    assert disk["free_space_bytes"] == 400 * (1024 ** 3)
