"""Job-file options supported by the file-only benchmark runner."""

import re


_VALUE_OPTIONS = frozenset("""
    bs direct group_reporting iodepth lat_percentiles log_avg_msec norandommap
    numjobs random_generator randrepeat rate rate_process runtime rw rwmixread
    size startdelay thinktime thinktime_spin thread time_based
""".split())
_BOOL_OPTIONS = frozenset({
    "direct", "group_reporting", "lat_percentiles", "norandommap",
    "randrepeat", "thread", "time_based",
})
_RW_MODES = frozenset({
    "read", "write", "randread", "randwrite", "rw",
    "readwrite", "randrw", "trim", "randtrim", "trimwrite",
})
_FILE_OPTIONS = {"filename", "write_bw_log", "write_lat_log", "write_iops_log"}
_LOCAL_ENGINES = {"sync", "psync", "vsync", "pvsync", "posixaio", "libaio", "io_uring"}
_WORKSPACE_FILES = {"fio_config.ini", "fio_output.json"}
_BASENAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*")
_VALUE = re.compile(r"[A-Za-z0-9_.,%+-]+")
_SIZE = re.compile(r"([0-9]{1,20})([kmgtep]?)(i?b)?", re.IGNORECASE)
_JOB_COUNT = re.compile(r"[0-9]{1,9}")
_MAX_CONFIG_BYTES = 65_536
_MAX_JOBS = 64
_MAX_NUMJOBS = 256
_MAX_IODEPTH = 1024
_MAX_RUNTIME_SECONDS = 604_800
_MAX_TOTAL_BYTES = 1 << 50


def _is_valid_option_value(key: str, value: str) -> bool:
    if key in _BOOL_OPTIONS:
        return value in {"0", "1"}
    if key == "rw":
        return value in _RW_MODES
    if key == "rwmixread":
        return bool(_JOB_COUNT.fullmatch(value)) and 0 <= int(value) <= 100
    if key == "iodepth":
        return bool(_JOB_COUNT.fullmatch(value)) and 1 <= int(value) <= _MAX_IODEPTH
    if key == "runtime":
        return bool(_JOB_COUNT.fullmatch(value)) and 1 <= int(value) <= _MAX_RUNTIME_SECONDS
    return bool(_VALUE.fullmatch(value))


def validate_job_file(config: str) -> int:
    """Validate a file-only job and return its benchmark data size in bytes."""
    if not isinstance(config, str):
        raise ValueError("Fio job file must be a string")
    if "\x00" in config or any(0xD800 <= ord(ch) <= 0xDFFF for ch in config):
        raise ValueError("Invalid byte in fio job file")
    if len(config.encode("utf-8")) > _MAX_CONFIG_BYTES:
        raise ValueError("Fio job file exceeds maximum allowed size")
    defaults = {}
    settings = None
    seen_global = False
    jobs = []
    for number, line in enumerate(config.splitlines(), start=1):
        line = line.strip()
        if not line or line.startswith(("#", ";")):
            continue
        if re.fullmatch(r"\[[A-Za-z0-9_.-]+\]", line):
            if line.lower() == "[global]":
                if line != "[global]":
                    raise ValueError(f"Unsupported or unsafe fio job setting on line {number}")
                if seen_global or jobs:
                    raise ValueError(f"Duplicate or misplaced [global] section on line {number}")
                seen_global = True
                settings = defaults
            else:
                if len(jobs) >= _MAX_JOBS:
                    raise ValueError("Fio job file exceeds maximum job count")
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
            allowed = key in _VALUE_OPTIONS and _is_valid_option_value(key, value)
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
        if (not size or not int(size[1])
                or (not size[2] and (size[3] or "").lower() == "ib")
                or not _JOB_COUNT.fullmatch(count) or not int(count)):
            raise ValueError("Fio jobs require a positive explicit byte size and job count")
        if int(count) > _MAX_NUMJOBS:
            raise ValueError("Fio numjobs exceeds maximum allowed limit")
        power = " kmgtep".index(size[2].lower() or " ")
        unit = 1000 if (size[3] or "").lower() == "b" else 1024  # fio's default kb_base
        size_bytes = int(size[1]) * unit**power
        filename = job.get("filename")
        if filename is None:
            generated_bytes += size_bytes * int(count)
        else:
            # Jobs that share a filename (incl. numjobs clones) share one file.
            named_files[filename] = max(named_files.get(filename, 0), size_bytes)
    total_bytes = generated_bytes + sum(named_files.values())
    if total_bytes > _MAX_TOTAL_BYTES:
        raise ValueError("Fio total allocation exceeds maximum allowed limit")
    return total_bytes
