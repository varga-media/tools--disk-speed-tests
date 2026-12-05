"""Hardening tests for bridge-server/validation.py (_validate_custom_fio_params).

Covers:
- Rejecting non-dict params with ValueError instead of AttributeError
- Rejecting bools, floats, inf/nan, newline-padded, and non-ASCII digit integer params
- Blocking trailing-newline INI injection in block_size and target_rate ($ vs fullmatch)
- Blocking zero, non-string, Unicode-digit, and oversized block_size / target_rate values
"""

import sys
from pathlib import Path

import pytest

BRIDGE_DIR = Path(__file__).resolve().parents[2] / "bridge-server"
if str(BRIDGE_DIR) not in sys.path:
    sys.path.insert(0, str(BRIDGE_DIR))

import validation


@pytest.mark.parametrize("bad_params", [None, [], "duration=10", 42])
def test_rejects_non_dict_params_with_value_error(bad_params):
    with pytest.raises(ValueError, match="dictionary"):
        validation._validate_custom_fio_params(bad_params)


@pytest.mark.parametrize(
    ("key", "bad_val"),
    [
        ("duration", True),
        ("numjobs", True),
        ("iodepth", True),
        ("rw_mix", False),
        ("duration", 10.9),
        ("duration", float("inf")),
        ("duration", "10\n"),
        ("numjobs", "٢"),
    ],
)
def test_rejects_bool_float_overflow_newline_and_unicode_int_params(key, bad_val):
    with pytest.raises(ValueError, match=key):
        validation._validate_custom_fio_params({key: bad_val})


class _FakeSize:
    def __str__(self):
        return "1M"


@pytest.mark.parametrize(
    "bad_bs",
    ["1M\n", "4k\n", "0k", "0M", "00G", "100G", "999999G", "١M", _FakeSize()],
)
def test_rejects_trailing_newline_zero_oversized_unicode_and_non_str_block_size(bad_bs):
    with pytest.raises(ValueError, match="block_size"):
        validation._validate_custom_fio_params({"block_size": bad_bs})


@pytest.mark.parametrize(
    "bad_rate",
    ["500M\n", "1G\n", "0", "0M", "00G", "500G", "999999G", "٥٠٠M", 0, False, 500],
)
def test_rejects_trailing_newline_zero_oversized_unicode_and_non_str_target_rate(bad_rate):
    with pytest.raises(ValueError, match="target_rate"):
        validation._validate_custom_fio_params({"target_rate": bad_rate})
