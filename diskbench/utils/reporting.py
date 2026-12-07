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


_MAX_REPORT_BYTES = 16 * 1024 * 1024


def decode_report(content):
    if not isinstance(content, (str, bytes)):
        raise ValueError("Benchmark report content must be str or bytes")
    content_size = len(content) if isinstance(content, bytes) else len(content.encode("utf-8", errors="surrogatepass"))
    if content_size > _MAX_REPORT_BYTES:
        raise ValueError("Benchmark report exceeds maximum allowed size")
    try:
        if isinstance(content, bytes):
            content = content.decode("utf-8")
        parsed = json.loads(
            content, object_pairs_hook=_unique_fields,
            parse_float=_finite_float, parse_constant=_finite_float,
        )
    except UnicodeDecodeError as exc:
        raise ValueError("Invalid UTF-8 in JSON report") from exc
    except RecursionError as exc:
        raise ValueError("Benchmark report nesting is too deep") from exc
    if not isinstance(parsed, dict):
        raise ValueError("Benchmark report must be a JSON object")
    return parsed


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
    if not isinstance(output, (str, os.PathLike)):
        raise ValueError("Benchmark output path must be a path-like string")
    raw_output = os.fspath(output)
    if not isinstance(raw_output, str):
        raise ValueError("Benchmark output path must be a path-like string")
    if not raw_output.strip():
        raise ValueError("Benchmark output path must not be empty")
    path = Path(raw_output).absolute()
    target = path.parent.resolve(strict=True) / path.name
    if is_system_path(str(target.parent)):
        raise ValueError("Refusing to write benchmark output in a system directory")
    try:
        mode = target.lstat().st_mode
    except FileNotFoundError:
        return target
    same_input = False
    if config_file:
        try:
            same_input = target.samefile(config_file)
        except FileNotFoundError:
            same_input = False
    if not stat.S_ISREG(mode) or same_input:
        raise ValueError("Benchmark output must be a regular file separate from the input")
    return target


def save_results(output, result, config_file=None):
    """Replace the target only after complete, valid serialization."""
    if not isinstance(result, dict):
        raise ValueError("Benchmark result must be a JSON object")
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
