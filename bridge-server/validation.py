"""Input validation helpers and security imports for the bridge server.

Contains regex constants, parameter limits, sanitization, and re-exports
of diskbench security utilities.
"""

import os
import re
import sys

# --- Path setup: ensure diskbench is importable ---
_base_dir = os.path.dirname(__file__)
_meipass = getattr(sys, '_MEIPASS', None)
_possible_diskbench_paths = [
    os.path.join(_base_dir, '..', 'diskbench'),  # source checkout
]
if _meipass:
    _possible_diskbench_paths.insert(0, os.path.join(_meipass, 'diskbench'))
for _p in _possible_diskbench_paths:
    if os.path.isdir(_p) and _p not in sys.path:
        sys.path.insert(0, _p)
        break

_repo_root = os.path.abspath(os.path.join(_base_dir, '..'))
if _repo_root not in sys.path:
    sys.path.insert(0, _repo_root)

# Re-export security utilities (tests patch these via bridge.validate_disk_path etc.)
from diskbench.utils.security import (
    validate_disk_path,
    is_system_path,
    check_available_space,
    resolve_benchmark_directory,
)

# --- Regex constants ---

_ASCII_INT_RE = re.compile(r'-?[0-9]+\Z', re.ASCII)
_BLOCK_SIZE_RE = re.compile(r'([1-9][0-9]*)([kKmMgG])\Z', re.ASCII)
_RATE_RE = re.compile(r'([1-9][0-9]*)([kKmMgG]?)\Z', re.ASCII)

_UNIT_MULTIPLIERS = {
    '': 1,
    'k': 1024,
    'm': 1024 ** 2,
    'g': 1024 ** 3,
}
_MIN_BLOCK_SIZE_BYTES = 1024
_MAX_BLOCK_SIZE_BYTES = 2 * 1024 ** 3
_MAX_TARGET_RATE_BYTES = 100 * 1024 ** 3

_PARAM_LIMITS = {
    'duration': (1, 43200),       # 1s - 12h
    'numjobs': (1, 16),
    'iodepth': (1, 256),
    'rw_mix': (0, 100),
}


def _sanitize_error(exc: Exception) -> str:
    """Return a generic error message without leaking system paths."""
    return f"Internal error: {type(exc).__name__}"


def _parse_strict_int(key: str, raw) -> int:
    """Parse an integer strictly, rejecting booleans, floats, newlines, and non-ASCII digits."""
    if type(raw) is int:
        return raw
    if isinstance(raw, str) and _ASCII_INT_RE.fullmatch(raw):
        return int(raw)
    raise ValueError(f"Parameter '{key}' must be an integer")


def _validate_custom_fio_params(params: dict) -> None:
    """Validate custom FIO parameters. Raises ValueError on bad input."""
    if not isinstance(params, dict):
        raise ValueError("Custom FIO parameters must be a dictionary")

    for key, (lo, hi) in _PARAM_LIMITS.items():
        raw = params.get(key)
        if raw is not None:
            val = _parse_strict_int(key, raw)
            if not (lo <= val <= hi):
                raise ValueError(f"Parameter '{key}' must be between {lo} and {hi}")

    bs = params.get('block_size', '1M')
    bs_match = _BLOCK_SIZE_RE.fullmatch(bs) if isinstance(bs, str) else None
    if bs_match is None:
        raise ValueError(
            f"Invalid block_size '{bs}'. Must match pattern like '4k', '1M', '2G'."
        )
    bs_bytes = int(bs_match.group(1)) * _UNIT_MULTIPLIERS[bs_match.group(2).lower()]
    if not (_MIN_BLOCK_SIZE_BYTES <= bs_bytes <= _MAX_BLOCK_SIZE_BYTES):
        raise ValueError(
            f"Invalid block_size '{bs}'. Must be between 1k and 2G."
        )

    rate = params.get('target_rate', '')
    if rate is not None:
        if not isinstance(rate, str):
            raise ValueError(
                f"Invalid target_rate '{rate}'. Must match pattern like '500M', '1G'."
            )
        if rate != '':
            rate_match = _RATE_RE.fullmatch(rate)
            if rate_match is None:
                raise ValueError(
                    f"Invalid target_rate '{rate}'. Must match pattern like '500M', '1G'."
                )
            rate_bytes = int(rate_match.group(1)) * _UNIT_MULTIPLIERS[rate_match.group(2).lower()]
            if not (1 <= rate_bytes <= _MAX_TARGET_RATE_BYTES):
                raise ValueError(
                    f"Invalid target_rate '{rate}'. Must be at most 100G."
                )
