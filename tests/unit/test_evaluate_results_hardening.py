"""Hardening regression tests for scripts/evaluate_results.py."""

import json
import os
import pytest

from scripts import evaluate_results


def test_missing_bw_min_keeps_stability_ratio_none_and_passes_thermal_maximum(tmp_path, capsys):
    raw = {
        "jobs": [
            {
                "read": {
                    "bw": 512000,
                    "iops": 30000,
                    "lat_ns": {"mean": 1_000_000},
                }
            }
        ]
    }
    source = tmp_path / "raw_no_bw_min.json"
    source.write_text(json.dumps(raw), encoding="utf-8")

    rc = evaluate_results.main(["--input", str(source), "--test-type", "thermal_maximum"])
    assert rc == 0
    report = json.loads(capsys.readouterr().out)
    assert report["metrics"]["stability_ratio"] is None
    assert report["status"] == "pass"
    assert report["reasons"] == []


def test_bw_min_exceeding_bw_mean_is_rejected_in_fio_extract_and_cli(tmp_path, capsys):
    raw = {
        "jobs": [
            {
                "read": {
                    "bw": 512000,
                    "bw_min": 900000,
                    "bw_mean": 500000,
                    "lat_ns": {"mean": 1_000_000},
                }
            }
        ]
    }
    with pytest.raises(ValueError, match="bw_min cannot exceed bw_mean"):
        evaluate_results._extract_summary_from_fio(raw)

    source = tmp_path / "corrupt_bw_min.json"
    source.write_text(json.dumps(raw), encoding="utf-8")
    rc = evaluate_results.main(["--input", str(source), "--test-type", "thermal_maximum"])
    assert rc == 2
    assert "bw_min cannot exceed bw_mean" in capsys.readouterr().err


@pytest.mark.parametrize("bad_summary", [None, [], "invalid", 42])
def test_evaluate_rejects_non_dict_summary_with_value_error(bad_summary):
    with pytest.raises(ValueError, match="summary must be a JSON object"):
        evaluate_results.evaluate("quick_max_mix", bad_summary)


def test_evaluate_and_cli_reject_stability_ratio_above_one(tmp_path, capsys):
    with pytest.raises(ValueError, match="stability_ratio must be between 0 and 1"):
        evaluate_results.evaluate(
            "thermal_maximum",
            {"total_read_bw": 512000, "avg_read_latency": 1.0, "stability_ratio": 2.5},
        )

    diskbench_report = {
        "test_info": {"test_mode": "thermal_maximum"},
        "fio_results": {
            "jobs": [{"read": {"bw": 512000}}],
            "summary": {
                "total_read_bw": 512000,
                "total_read_iops": 30000,
                "avg_read_latency": 1.0,
                "stability_ratio": 2.5,
            },
        },
    }
    source = tmp_path / "bad_ratio.json"
    source.write_text(json.dumps(diskbench_report), encoding="utf-8")
    rc = evaluate_results.main(["--input", str(source)])
    assert rc == 2
    assert "stability_ratio must be between 0 and 1" in capsys.readouterr().err


def test_evaluate_returns_defensive_copy_of_thresholds():
    original_min = evaluate_results.THRESHOLDS["quick_max_mix"]["min_bw_mb"]
    result = evaluate_results.evaluate(
        "quick_max_mix",
        {"total_read_bw": 600 * 1024, "total_read_iops": 30000, "avg_read_latency": 1.0},
    )
    try:
        result["thresholds"]["min_bw_mb"] = 999999
        assert evaluate_results.THRESHOLDS["quick_max_mix"]["min_bw_mb"] == original_min
    finally:
        evaluate_results.THRESHOLDS["quick_max_mix"]["min_bw_mb"] = original_min


def test_cli_rejects_symlink_input_report(tmp_path, capsys):
    real = tmp_path / "real.json"
    real.write_text(
        json.dumps({"jobs": [{"read": {"bw": 600 * 1024, "lat_ns": {"mean": 1_000_000}}}]}),
        encoding="utf-8",
    )
    link = tmp_path / "link.json"
    os.symlink(real, link)

    rc = evaluate_results.main(["--input", str(link), "--test-type", "prores_422_real"])
    assert rc == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Cannot evaluate" in captured.err


def test_cli_rejects_non_regular_input_directory_with_regular_file_error(tmp_path, capsys):
    subdir = tmp_path / "not_a_file"
    subdir.mkdir()

    rc = evaluate_results.main(["--input", str(subdir)])
    assert rc == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "regular file" in captured.err


def test_cli_rejects_oversized_input_before_reading_or_decoding(tmp_path, capsys):
    big = tmp_path / "oversized.json"
    with open(big, "wb") as handle:
        handle.write(b"\xff")
        handle.truncate(17 * 1024 * 1024)

    rc = evaluate_results.main(["--input", str(big)])
    assert rc == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "maximum allowed size" in captured.err
