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
_SIZE = re.compile(r"([0-9]{1,20})([kmgtep]?)(i?b)?", re.IGNORECASE)
_JOB_COUNT = re.compile(r"[0-9]{1,9}")


def validate_job_file(config: str) -> int:
    """Validate a file-only job and return its benchmark data size in bytes."""
    if "\x00" in config:
        raise ValueError("Invalid byte in fio job file")
    defaults = {}
    settings = None
    jobs = []
    for number, line in enumerate(config.splitlines(), start=1):
        line = line.strip()
        if not line or line.startswith(("#", ";")):
            continue
        if re.fullmatch(r"\[[A-Za-z0-9_.-]+\]", line):
            if line == "[global]":
                settings = defaults
            else:
                settings = defaults.copy()
                jobs.append(settings)
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if key in _FILE_OPTIONS:
            allowed = _BASENAME.fullmatch(value) and value.lower() not in _WORKSPACE_FILES
        elif key == "ioengine":
            allowed = value in _LOCAL_ENGINES
        else:
            allowed = key in _VALUE_OPTIONS and _VALUE.fullmatch(value)
        if not allowed or settings is None:
            raise ValueError(f"Unsupported or unsafe fio job setting on line {number}")
        settings[key] = value

    if not jobs:
        raise ValueError("Fio job file must contain at least one job")

    named_files = {}
    generated_bytes = 0
    for job in jobs:
        size = _SIZE.fullmatch(job.get("size", ""))
        count = job.get("numjobs", "1")
        if not size or not int(size[1]) or not _JOB_COUNT.fullmatch(count) or not int(count):
            raise ValueError("Fio jobs require a positive explicit byte size and job count")
        power = " kmgtep".index(size[2].lower() or " ")
        unit = 1000 if (size[3] or "").lower() == "ib" else 1024  # fio's default kb_base
        size_bytes = int(size[1]) * unit**power
        filename = job.get("filename")
        if filename is None:
            generated_bytes += size_bytes * int(count)
        else:
            named_files[filename] = max(named_files.get(filename, 0), size_bytes)
    return generated_bytes + sum(named_files.values())
