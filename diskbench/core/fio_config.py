"""Job-file options supported by the file-only benchmark runner."""

import re


_VALUE_OPTIONS = frozenset("""
    bs direct group_reporting iodepth lat_percentiles log_avg_msec norandommap
    numjobs random_generator randrepeat rate rate_process runtime rw rwmixread
    size startdelay thinktime thinktime_spin thread time_based
""".split())
_FILE_OPTIONS = {"filename", "write_bw_log", "write_lat_log", "write_iops_log"}
_LOCAL_ENGINES = {"sync", "psync", "vsync", "pvsync", "posixaio", "libaio", "io_uring"}
_WORKSPACE_FILES = {"fio_config.ini", "fio_output.json"}
_BASENAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*")
_VALUE = re.compile(r"[A-Za-z0-9_.,%+-]+")


def validate_job_file(config: str) -> None:
    """Reject options that could access files outside fio's working directory."""
    if "\x00" in config:
        raise ValueError("Invalid byte in fio job file")
    for number, line in enumerate(config.splitlines(), start=1):
        line = line.strip()
        if not line or line.startswith(("#", ";")) or re.fullmatch(r"\[[A-Za-z0-9_.-]+\]", line):
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if key in _FILE_OPTIONS:
            allowed = _BASENAME.fullmatch(value) and value.lower() not in _WORKSPACE_FILES
        elif key == "ioengine":
            allowed = value in _LOCAL_ENGINES
        else:
            allowed = key in _VALUE_OPTIONS and _VALUE.fullmatch(value)
        if not allowed:
            raise ValueError(f"Unsupported or unsafe fio job setting on line {number}")
