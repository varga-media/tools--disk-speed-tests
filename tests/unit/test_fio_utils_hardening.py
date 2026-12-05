"""Regression tests for bridge-server/fio_utils.py hardening (Wave 54)."""

import logging
import sys
from pathlib import Path

import pytest

BRIDGE_DIR = Path(__file__).resolve().parents[2] / "bridge-server"
if str(BRIDGE_DIR) not in sys.path:
    sys.path.insert(0, str(BRIDGE_DIR))

import fio_utils
from fio_utils import FioUtilsMixin


class _FakeSize:
    def __init__(self, text):
        self._text = text

    def __str__(self):
        return self._text


def _make_mixin():
    mixin = FioUtilsMixin()
    mixin.logger = logging.getLogger("test_fio_utils_hardening")
    return mixin


class TestGenerateCustomFioConfigHardening:
    @pytest.mark.parametrize("bad_params", [None, [], "invalid", 42])
    def test_rejects_non_dict_params(self, bad_params, tmp_path, monkeypatch):
        monkeypatch.setenv("TMPDIR", str(tmp_path))
        mixin = _make_mixin()
        with pytest.raises(ValueError, match="dictionary"):
            mixin._generate_custom_fio_config(bad_params)

    @pytest.mark.parametrize(
        "bad_block_size",
        [
            "1M\u2028ioengine=external",
            "1M\x00evil",
            "$(id)",
            "500G",
        ],
    )
    def test_rejects_malicious_or_out_of_range_block_size(self, bad_block_size, tmp_path, monkeypatch):
        monkeypatch.setenv("TMPDIR", str(tmp_path))
        mixin = _make_mixin()
        with pytest.raises(ValueError, match="block_size"):
            mixin._generate_custom_fio_config({"block_size": bad_block_size})
        assert list(tmp_path.iterdir()) == []

    @pytest.mark.parametrize(
        "bad_rate",
        [
            "500M\u2028exec_prerun=id",
            "500M;id",
            "200G",
        ],
    )
    def test_rejects_malicious_or_out_of_range_target_rate(self, bad_rate, tmp_path, monkeypatch):
        monkeypatch.setenv("TMPDIR", str(tmp_path))
        mixin = _make_mixin()
        with pytest.raises(ValueError, match="target_rate"):
            mixin._generate_custom_fio_config({"target_rate": bad_rate})
        assert list(tmp_path.iterdir()) == []

    @pytest.mark.parametrize(
        "bad_params",
        [
            {"duration": True},
            {"duration": -5},
            {"numjobs": 999},
            {"iodepth": 0},
            {"rw_mix": 150},
        ],
    )
    def test_rejects_invalid_numeric_custom_params(self, bad_params, tmp_path, monkeypatch):
        monkeypatch.setenv("TMPDIR", str(tmp_path))
        mixin = _make_mixin()
        with pytest.raises(ValueError, match="Parameter"):
            mixin._generate_custom_fio_config(bad_params)
        assert list(tmp_path.iterdir()) == []


class TestDirectAndQlabFioInputHardening:
    @pytest.mark.parametrize("bad_params", [["bad"], "bad", 123])
    def test_run_direct_fio_test_rejects_non_dict_params(self, bad_params):
        mixin = _make_mixin()
        res = mixin.run_direct_fio_test(bad_params)
        assert res["success"] is False
        assert "dictionary" in res["error"]

    def test_run_direct_fio_test_rejects_non_string_size_object(self, tmp_path, monkeypatch):
        mixin = _make_mixin()
        monkeypatch.setattr(fio_utils, "resolve_benchmark_directory", lambda p: str(tmp_path))
        monkeypatch.setattr(fio_utils, "is_system_path", lambda p: False)
        monkeypatch.setattr(fio_utils, "validate_disk_path", lambda p: True)
        monkeypatch.setattr(fio_utils, "check_available_space", lambda p, g: True)
        monkeypatch.setattr(mixin, "_find_fio_binary", lambda *_: None)
        res = mixin.run_direct_fio_test({"target_path": str(tmp_path), "size": _FakeSize("100M")})
        assert res["success"] is False
        assert "must be a string" in res["error"]

    def test_run_direct_fio_test_rejects_excessive_size_over_64g(self, tmp_path, monkeypatch):
        mixin = _make_mixin()
        monkeypatch.setattr(fio_utils, "resolve_benchmark_directory", lambda p: str(tmp_path))
        monkeypatch.setattr(fio_utils, "is_system_path", lambda p: False)
        monkeypatch.setattr(fio_utils, "validate_disk_path", lambda p: True)
        monkeypatch.setattr(fio_utils, "check_available_space", lambda p, g: True)
        monkeypatch.setattr(mixin, "_find_fio_binary", lambda *_: None)
        res = mixin.run_direct_fio_test({"target_path": str(tmp_path), "size": "999999999G"})
        assert res["success"] is False
        assert "64G" in res["error"]

    @pytest.mark.parametrize("bad_params", [None, [], 123])
    def test_run_qlab_test_direct_rejects_non_dict_params(self, bad_params):
        mixin = _make_mixin()
        res = mixin.run_qlab_test_direct(bad_params)
        assert res["success"] is False
        assert "dictionary" in res["error"]

    @pytest.mark.parametrize("bad_type", [["quick_max_speed"], {"id": "quick_max_speed"}, 42])
    def test_run_qlab_test_direct_rejects_non_string_or_unhashable_test_type(self, bad_type):
        mixin = _make_mixin()
        res = mixin.run_qlab_test_direct({"test_type": bad_type})
        assert res["success"] is False
        assert "Invalid test_type" in res["error"]


class TestComputeTimeoutHardening:
    @pytest.mark.parametrize(
        "bad_args",
        [
            None,
            123,
            ["--test", None],
            ["--test", 42],
            ["--test", ["show"]],
        ],
    )
    def test_compute_timeout_handles_malformed_args_safely(self, bad_args):
        assert FioUtilsMixin._compute_timeout(bad_args) == 300
