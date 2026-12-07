#!/usr/bin/env python3
"""
Evaluate diskbench or raw FIO JSON against QLab show targets.

Usage:
  python scripts/evaluate_results.py --input path/to/results.json [--test-type quick_max_mix|prores_422_real|prores_422_hq_real|thermal_maximum] [--output report.json]

Notes:
- Automatically detects diskbench JSON (top-level 'fio_results') vs raw FIO JSON (top-level 'jobs').
- Throughput comparisons use read bandwidth in MB/s (KiB/s / 1024) aggregated across jobs.
- Latency uses avg_read_latency from diskbench summary if available, else computes mean(ns)->ms across jobs.
- Stability for show tests is approximated via (sum bw_min / sum bw_mean) if fields exist; otherwise 'unknown'.

Thresholds (raised minima):
- quick_max_mix: min_bw_mb=300, rec_bw_mb=500, lat_ms<=2.0, iops_min=20000
- prores_422_real: min_bw_mb=350, rec_bw_mb=500, excellent>=600, lat_ms<=3.0
- prores_422_hq_real: min_bw_mb=700, rec_bw_mb=1000, excellent>=1200, lat_ms<=3.0
- thermal_maximum: min_bw_mb=400, stability_ratio_min=0.7, lat_ms<=3.0
"""
import argparse
import json
import math
import os
from pathlib import Path
import stat
import sys
from typing import Dict, Any, Tuple

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from diskbench.utils.reporting import (
    _MAX_REPORT_BYTES,
    benchmark_fio_report,
    decode_report,
    save_results,
    validate_fio_jobs,
)

THRESHOLDS = {
    "quick_max_mix": {
        "min_bw_mb": 300,
        "rec_bw_mb": 500,
        "excellent_bw_mb": 600,
        "lat_ms": 2.0,
        "iops_min": 20000,
    },
    "prores_422_real": {
        "min_bw_mb": 350,
        "rec_bw_mb": 500,
        "excellent_bw_mb": 600,
        "lat_ms": 3.0,
    },
    "prores_422_hq_real": {
        "min_bw_mb": 700,
        "rec_bw_mb": 1000,
        "excellent_bw_mb": 1200,
        "lat_ms": 3.0,
    },
    "thermal_maximum": {
        "min_bw_mb": 400,
        "lat_ms": 3.0,
        "stability_ratio_min": 0.7,  # bw_min / bw_mean across jobs
    },
}


def _extract_summary_from_diskbench(data: Dict[str, Any]) -> Tuple[Dict[str, Any], str]:
    fio = benchmark_fio_report(data)
    info = data.get("test_info", {})
    if not isinstance(info, dict):
        raise ValueError("Invalid benchmark test_info")
    test_type = info.get("test_mode") or info.get("test_name") or "unknown"
    return fio["summary"], str(test_type)


def _extract_summary_from_fio(data: Dict[str, Any]) -> Dict[str, Any]:
    jobs = validate_fio_jobs(data)

    # Aggregate like diskbench.core.fio_runner
    def _bw_kib(io: Dict[str, Any]) -> float:
        bw = _metric(io.get("bw", 0), "bw")
        return bw or _metric(io.get("bw_bytes", 0), "bw_bytes") / 1024.0

    total_read_iops = 0.0
    total_write_iops = 0.0
    total_read_bw_kib = 0.0
    total_write_bw_kib = 0.0
    read_latencies_ns = []
    write_latencies_ns = []
    # Stability estimation
    sum_bw_min = 0.0
    sum_bw_mean = 0.0
    has_bw_min = False

    for job in jobs:
        read = job.get("read", {})
        write = job.get("write", {})
        total_read_iops += _metric(read.get("iops", read.get("iops_mean", 0)), "read iops")
        total_write_iops += _metric(write.get("iops", write.get("iops_mean", 0)), "write iops")
        total_read_bw_kib += _bw_kib(read)
        total_write_bw_kib += _bw_kib(write)
        rl = _metric(read.get("lat_ns", {}).get("mean", 0), "read latency")
        wl = _metric(write.get("lat_ns", {}).get("mean", 0), "write latency")
        if rl:
            read_latencies_ns.append(rl)
        if wl:
            write_latencies_ns.append(wl)
        # Stability fields if present
        if "bw_min" in read:
            bw_min = _metric(read["bw_min"], "bw_min")
            bw_mean = _metric(read.get("bw_mean", _bw_kib(read)), "bw_mean")
            if bw_min > bw_mean:
                raise ValueError("bw_min cannot exceed bw_mean")
            sum_bw_min += bw_min
            sum_bw_mean += bw_mean
            has_bw_min = True

    avg_read_latency_ms = (sum(read_latencies_ns) / len(read_latencies_ns) / 1_000_000.0) if read_latencies_ns else 0.0
    avg_write_latency_ms = (sum(write_latencies_ns) / len(write_latencies_ns) / 1_000_000.0) if write_latencies_ns else 0.0

    summary = {
        "total_read_iops": total_read_iops,
        "total_write_iops": total_write_iops,
        "total_read_bw": total_read_bw_kib,   # KiB/s
        "total_write_bw": total_write_bw_kib, # KiB/s
        "avg_read_latency": avg_read_latency_ms,
        "avg_write_latency": avg_write_latency_ms,
        "stability_ratio": (sum_bw_min / sum_bw_mean) if (has_bw_min and sum_bw_mean > 0) else None,
    }
    return summary


def _metric(value, name):
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a non-negative, finite number")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError(f"{name} must be a non-negative, finite number") from error
    if not math.isfinite(number) or number < 0:
        raise ValueError(f"{name} must be a non-negative, finite number")
    return number


def evaluate(test_type: str, summary: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(summary, dict):
        raise ValueError("summary must be a JSON object")
    test_type = str(test_type)
    # Normalize legacy aliases
    aliases = {
        "quick_max_speed": "quick_max_mix",
        "qlab_prores_422_show": "prores_422_real",
        "qlab_prores_hq_show": "prores_422_hq_real",
        "max_sustained": "thermal_maximum",
    }
    if test_type in aliases:
        test_type = aliases[test_type]

    thr = THRESHOLDS.get(test_type)
    if not thr:
        # Default conservative thresholds
        thr = {"min_bw_mb": 300, "lat_ms": 3.0}

    read_bw_mb = _metric(summary.get("total_read_bw", 0.0), "total_read_bw") / 1024.0
    read_iops = _metric(summary.get("total_read_iops", 0.0), "total_read_iops")
    read_lat = _metric(summary.get("avg_read_latency", 0.0), "avg_read_latency")
    stability_ratio = summary.get("stability_ratio")
    if stability_ratio is not None:
        stability_ratio = _metric(stability_ratio, "stability_ratio")
        if stability_ratio > 1.0:
            raise ValueError("stability_ratio must be between 0 and 1")

    status = "fail"
    reasons = []

    # Base checks
    if read_bw_mb < thr.get("min_bw_mb", 0):
        reasons.append(f"read_bw_mb {read_bw_mb:.1f} < min {thr['min_bw_mb']}")
    if read_lat and read_lat > thr.get("lat_ms", 999):
        reasons.append(f"latency {read_lat:.2f}ms > {thr['lat_ms']}ms")
    if test_type == "quick_max_mix" and read_iops < thr.get("iops_min", 0):
        reasons.append(f"read_iops {read_iops:.0f} < min {thr['iops_min']}")
    if test_type in ("prores_422_real", "prores_422_hq_real", "thermal_maximum") and stability_ratio is not None:
        min_ratio = thr.get("stability_ratio_min", 0.0)
        if min_ratio and stability_ratio < min_ratio:
            reasons.append(f"stability_ratio {stability_ratio:.2f} < {min_ratio}")

    if not reasons:
        # Meets minimums; check for recommended/excellent
        rec = thr.get("rec_bw_mb")
        exc = thr.get("excellent_bw_mb") or (rec * 1.2 if rec else None)
        if exc and read_bw_mb >= exc and read_lat <= thr.get("lat_ms", 999):
            status = "excellent"
        elif rec and read_bw_mb >= rec and read_lat <= thr.get("lat_ms", 999):
            status = "pass"
        else:
            status = "pass"  # meets minimums
    else:
        status = "fail"

    return {
        "test_type": test_type,
        "metrics": {
            "read_bw_mb": round(read_bw_mb, 1),
            "read_iops": round(read_iops, 1),
            "avg_read_latency_ms": round(read_lat, 3),
            "stability_ratio": round(stability_ratio, 3) if stability_ratio is not None else None,
        },
        "thresholds": dict(thr),
        "status": status,
        "reasons": reasons,
    }


def _read_input_report(path_str: str) -> str:
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    fd = os.open(path_str, flags)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("Input report must be a regular file")
        if info.st_size > _MAX_REPORT_BYTES:
            raise ValueError("Benchmark report exceeds maximum allowed size")
        with os.fdopen(fd, "rb", closefd=False) as handle:
            raw = handle.read(_MAX_REPORT_BYTES + 1)
        return raw.decode("utf-8-sig")
    finally:
        os.close(fd)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Evaluate diskbench/FIO results for QLab show readiness")
    ap.add_argument("--input", required=True, help="Path to diskbench or raw FIO JSON")
    ap.add_argument("--test-type", default=None, help="Override test type if not embedded in JSON")
    ap.add_argument("--output", default=None, help="Optional output file for evaluation JSON")
    args = ap.parse_args(argv)

    try:
        data = decode_report(_read_input_report(args.input))
        if isinstance(data, dict) and "fio_results" in data:
            summary, embedded_type = _extract_summary_from_diskbench(data)
        else:
            summary = _extract_summary_from_fio(data)
            embedded_type = "unknown"
        result = evaluate(args.test_type or embedded_type, summary)
        out = json.dumps(result, indent=2, allow_nan=False)
    except (OSError, ValueError, TypeError, OverflowError, RecursionError) as error:
        print(f"Cannot evaluate {args.input}: {error}", file=sys.stderr)
        return 2
    if args.output:
        try:
            save_results(args.output, result, args.input)
        except (OSError, ValueError, RuntimeError) as error:
            print(f"Cannot export {args.output}: {error}", file=sys.stderr)
            return 1
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())

