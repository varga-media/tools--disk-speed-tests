"""Read and publish benchmark JSON without accepting corrupt reports."""

import json
import math
import os
from pathlib import Path
import stat
import tempfile

from .security import is_system_path


def _unique_fields(pairs):
    fields = {}
    for key, value in pairs:
        if key in fields:
            raise ValueError(f"Duplicate JSON field: {key!r}")
        fields[key] = value
    return fields


def _finite_float(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("Non-finite number in JSON report")
    return number


def decode_report(content):
    return json.loads(
        content, object_pairs_hook=_unique_fields,
        parse_float=_finite_float, parse_constant=_finite_float,
    )


def validate_fio_jobs(report):
    jobs = report.get("jobs") if isinstance(report, dict) else None
    if not isinstance(jobs, list) or not jobs or "error" in report:
        raise ValueError("Missing or failed fio job results")
    for job in jobs:
        if not isinstance(job, dict) or type(job.get("error", 0)) is not int or job.get("error", 0):
            raise ValueError("Invalid or failed fio job in benchmark results")
        for direction in ("read", "write", "trim"):
            stats = job.get(direction, {})
            if not isinstance(stats, dict) or not isinstance(stats.get("lat_ns", {}), dict):
                raise ValueError(f"Invalid fio {direction} statistics")
    return jobs


def benchmark_fio_report(result):
    if not isinstance(result, dict) or "error" in result:
        raise ValueError("Missing or failed disk benchmark result")
    report = result.get("fio_results")
    validate_fio_jobs(report)
    if not isinstance(report.get("summary"), dict):
        raise ValueError("Missing fio summary in benchmark result")
    return report


def report_target(output, config_file=None):
    path = Path(output).absolute()
    target = path.parent.resolve(strict=True) / path.name
    if is_system_path(str(target.parent)):
        raise ValueError("Refusing to write benchmark output in a system directory")
    try:
        mode = target.lstat().st_mode
    except FileNotFoundError:
        return target
    if not stat.S_ISREG(mode) or (config_file and target.samefile(config_file)):
        raise ValueError("Benchmark output must be a regular file separate from the input")
    return target


def save_results(output, result, config_file=None):
    """Replace the target only after complete, valid serialization."""
    target = report_target(output, config_file)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=target.parent,
            prefix=".diskbench-result-", delete=False,
        ) as handle:
            temporary = Path(handle.name)
            json.dump(result, handle, indent=2, allow_nan=False)
        os.replace(temporary, target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
