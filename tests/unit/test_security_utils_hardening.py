"""Security and robustness hardening tests for diskbench/utils/security.py."""

import pytest

from diskbench.utils import security


def test_validate_disk_path_rejects_traversal_on_existing_directory(tmp_path):
    sub = tmp_path / "sub"
    sub.mkdir()
    assert security.validate_disk_path(f"{sub}/..") is False


@pytest.mark.parametrize(
    "bad_path",
    [
        "../secret.json",
        "~/secret.json",
        "sub/../../escape.json",
    ],
)
def test_validate_file_path_rejects_traversal_and_tilde_before_abspath(bad_path):
    assert security.validate_file_path(bad_path, must_exist=False, must_be_writable=False) is False


def test_validate_file_path_rejects_nul_byte_without_crashing(tmp_path):
    assert security.validate_file_path(f"{tmp_path}/out.json\x00") is False


@pytest.mark.parametrize(
    "args,forbidden",
    [
        (["--name=ok", "--exec_prerun", "id"], {"--exec_prerun", "id"}),
        (["--name=ok", "--exec_postrun", "whoami"], {"--exec_postrun", "whoami"}),
        (["--name=ok", "--trigger", "/tmp/evil.sh"], {"--trigger", "/tmp/evil.sh"}),
        (["--name=ok", "--client", "attacker:8765"], {"--client", "attacker:8765"}),
    ],
)
def test_validate_fio_parameters_blocks_underscore_and_split_token_exec(args, forbidden):
    filtered = security.validate_fio_parameters(args)
    assert filtered == ["--name=ok"]
    assert forbidden.isdisjoint(filtered)


@pytest.mark.parametrize(
    "bad_arg",
    [
        "--SERVER=0.0.0.0",
        "--CLIENT=attacker",
        "--TRIGGER=/tmp/pwn.sh",
    ],
)
def test_validate_fio_parameters_blocks_uppercase_dangerous_options(bad_arg):
    filtered = security.validate_fio_parameters(["--name=ok", bad_arg])
    assert filtered == ["--name=ok"]


@pytest.mark.parametrize(
    "args",
    [
        ["--name=ok", "--ioengine=external:/tmp/evil.so"],
        ["--name=ok", "--ioengine", "external:/tmp/evil.so"],
    ],
)
def test_validate_fio_parameters_blocks_external_ioengine_rce(args):
    filtered = security.validate_fio_parameters(args)
    assert filtered == ["--name=ok"]


@pytest.mark.parametrize(
    "args",
    [
        ["--name=ok", "--ioengine=exec", "--program=/bin/sh"],
        ["--name=ok", "--ioengine", "exec", "--program=/bin/sh"],
        ["--name=ok", "--IOENGINE=EXEC"],
    ],
)
def test_validate_fio_parameters_blocks_exec_ioengine(args):
    filtered = security.validate_fio_parameters(args)
    assert not any("exec" in arg.lower() for arg in filtered)
    assert "--name=ok" in filtered


def test_validate_fio_parameters_keeps_local_ioengine():
    args = ["--name=ok", "--ioengine=psync", "--ioengine", "libaio"]
    assert security.validate_fio_parameters(args) == args


def test_validate_fio_parameters_blocks_control_chars_and_newlines():
    filtered = security.validate_fio_parameters(
        ["--name=ok", "--name=bad\nexec_prerun=id", "--rw=read\x00"]
    )
    assert filtered == ["--name=ok"]


def test_sanitize_filename_strips_control_characters():
    cleaned = security.sanitize_filename("report\x00\r\n\x1f.json")
    assert "\x00" not in cleaned
    assert "\r" not in cleaned
    assert "\n" not in cleaned
    assert "\x1f" not in cleaned


def test_sanitize_filename_enforces_255_char_limit_with_long_extension():
    cleaned = security.sanitize_filename("a" * 300 + "." + "x" * 20)
    assert len(cleaned) <= 255


def test_is_system_path_fails_closed_on_empty_string():
    assert security.is_system_path("") is True


def test_is_system_path_fails_closed_on_nul_byte():
    assert security.is_system_path("/tmp\x00") is True
