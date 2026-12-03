import errno
import json
import logging
import os
from pathlib import Path
import plistlib
import stat
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from diskbench.commands.test import DiskTestCommand
from diskbench.commands.setup import SetupManager
from diskbench.core.fio_config import validate_job_file
from diskbench.core.fio_runner import FioRunner
from diskbench.core.qlab_patterns import QLabTestPatterns
from diskbench.main import save_results
from diskbench.utils.security import resolve_benchmark_directory


BRIDGE_DIR = Path(__file__).resolve().parents[2] / "bridge-server"
if str(BRIDGE_DIR) not in sys.path:
    sys.path.insert(0, str(BRIDGE_DIR))

from fio_utils import FioUtilsMixin
from process_manager import ProcessManagerMixin


@pytest.fixture
def runner(monkeypatch):
    monkeypatch.setattr(FioRunner, "_find_fio_binary", lambda self: "/test/fio")
    return FioRunner()


@pytest.mark.parametrize("existing", ["directory", "symlink"])
def test_runner_never_reuses_or_cleans_foreign_workspace(runner, tmp_path, monkeypatch, existing):
    workspace = tmp_path / "workspace"
    if existing == "directory":
        workspace.mkdir()
    else:
        target = tmp_path / "foreign"
        target.mkdir()
        workspace.symlink_to(target, target_is_directory=True)
    original_config = workspace / "fio_config.ini"
    original_config.write_text("owner data")
    spawn = Mock()
    monkeypatch.setattr(subprocess, "Popen", spawn)

    result = runner.run_fio_test("[job]\nfilename=benchmark.dat\nsize=1G", str(workspace), 0)

    assert "error" in result
    spawn.assert_not_called()
    assert original_config.read_text() == "owner data"


def test_every_builtin_uses_its_private_workspace(runner, tmp_path, monkeypatch):
    target = tmp_path / "a drive & label"
    target.mkdir()
    preserved = target / "benchmark.dat"
    preserved.write_text("existing data")
    workspace_paths = []

    def fake_fio(args, *, cwd, **kwargs):
        workspace = Path(cwd)
        assert workspace.parent == target
        assert stat.S_IMODE(workspace.stat().st_mode) == 0o700
        config = Path(args[-1])
        assert config.parent == workspace
        assert "filename=benchmark.dat" in config.read_text()
        (workspace / "benchmark.dat").write_text("only scratch data")
        (workspace / "fio_output.json").write_text(json.dumps({"jobs": [{"jobname": "test"}]}))
        workspace_paths.append(workspace)
        return SimpleNamespace(communicate=lambda: ("", ""), returncode=0)

    monkeypatch.setattr(subprocess, "Popen", fake_fio)
    monkeypatch.setattr("diskbench.commands.test.get_system_info", lambda: {})
    monkeypatch.setattr("diskbench.commands.test.check_available_space", lambda *_: True)
    command = DiskTestCommand()
    command.fio_runner = runner
    for mode in QLabTestPatterns().get_ordered_tests():
        assert command.execute_builtin_test(str(target), mode.value, 1, "unused")
    assert len(set(workspace_paths)) == 4
    assert all(not path.exists() for path in workspace_paths)
    assert preserved.read_text() == "existing data"


@pytest.mark.parametrize("setting", [
    "filename=sibling/data.dat",
    "directory=other",
    "include other.fio",
    "ioengine=external",
    "write_lat_log=other/latency",
    "filename=${UNRESOLVED}",
])
def test_custom_job_rejects_settings_outside_supported_workspace(
    runner, tmp_path, monkeypatch, setting,
):
    spawn = Mock()
    monkeypatch.setattr(subprocess, "Popen", spawn)
    workspace = tmp_path / "new"
    result = runner.run_fio_test(f"[job]\n{setting}\nsize=1G", str(workspace), 0)
    assert "unsafe fio job setting" in result["error"]
    spawn.assert_not_called()
    assert not workspace.exists()


def test_raw_device_alias_resolves_only_to_a_mounted_directory(tmp_path, monkeypatch):
    run = Mock(return_value=SimpleNamespace(stdout=plistlib.dumps({"MountPoint": str(tmp_path)})))
    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(os.path, "ismount", lambda path: path == str(tmp_path))
    assert resolve_benchmark_directory("/dev/disk4s1") == str(tmp_path)
    assert run.call_args.args[0] == ["diskutil", "info", "-plist", "/dev/disk4s1"]
    run.return_value.stdout = plistlib.dumps({})
    with pytest.raises(ValueError, match="no mounted filesystem"):
        resolve_benchmark_directory("/dev/disk4s1")


def test_bridge_rejects_stale_volume_alias_before_spawning(tmp_path, monkeypatch):
    bridge = FioUtilsMixin()
    bridge.logger = logging.getLogger(__name__)
    monkeypatch.setattr(bridge, "_find_fio_binary", lambda *_: "/test/fio")
    realpath = os.path.realpath
    volume = "/Volumes/test-volume"
    monkeypatch.setattr(os.path, "realpath", lambda path: str(tmp_path) if path == volume else realpath(path))
    monkeypatch.setattr(os.path, "ismount", lambda _: False)
    spawn = Mock()
    monkeypatch.setattr(subprocess, "run", spawn)

    result = bridge.run_direct_fio_test({"target_path": volume, "size": "1M"})

    assert result["success"] is False
    assert "mounted volume" in result["error"]
    spawn.assert_not_called()
    assert not list(tmp_path.iterdir())


def test_fio_space_budget_counts_distinct_files_and_inherited_clones():
    config = (
        "[global]\nsize=1G\nnumjobs=3\n"
        "[generated]\n"
        "[named]\nfilename=shared.dat\n"
        "[same-file]\nfilename=shared.dat\nsize=2G\n"
        "[other]\nfilename=other.dat\nsize=512M\n"
    )
    assert validate_job_file(config) == 5 * 1024**3 + 512 * 1024**2


@pytest.mark.parametrize("setting", ["size=0", "size=50%", "size=1G\nnumjobs=0"])
def test_runner_rejects_unknown_or_zero_allocation_before_spawning(runner, tmp_path, monkeypatch, setting):
    workspace = tmp_path / "scratch"
    spawn = Mock()
    monkeypatch.setattr(subprocess, "Popen", spawn)

    result = runner.run_fio_test(f"[job]\n{setting}", str(workspace), 0)

    assert "positive explicit byte size and job count" in result["error"]
    spawn.assert_not_called()
    assert not workspace.exists()


def test_custom_command_checks_total_allocation_before_fio(tmp_path, monkeypatch, runner):
    config = tmp_path / "custom.fio"
    config.write_text("[job]\nsize=3G\nnumjobs=2\n")
    monkeypatch.setattr(os, "statvfs", lambda _: SimpleNamespace(
        f_bavail=4, f_frsize=1024**3, f_flag=0, f_files=100, f_favail=20,
    ))
    spawn = Mock()
    monkeypatch.setattr(subprocess, "Popen", spawn)
    command = DiskTestCommand()
    command.fio_runner = runner

    assert command.execute_custom_test(str(tmp_path), str(config), 1, "unused") is None
    spawn.assert_not_called()
    assert list(tmp_path.iterdir()) == [config]


@pytest.mark.parametrize("error_number", [errno.ENOSPC, errno.EDQUOT])
def test_runner_cleans_owned_workspace_if_config_write_hits_storage_limit(
    runner, tmp_path, monkeypatch, error_number,
):
    workspace = tmp_path / "scratch"
    spawn = Mock()
    monkeypatch.setattr(subprocess, "Popen", spawn)
    monkeypatch.setattr("diskbench.core.fio_runner.check_available_space", lambda *_: True)

    def fail_write(*_):
        assert workspace.is_dir()
        raise OSError(error_number, "storage limit")

    monkeypatch.setattr("diskbench.core.fio_runner.open", fail_write, raising=False)

    result = runner.run_fio_test("[job]\nsize=1M", str(workspace), 0)

    assert "storage limit" in result["error"]
    spawn.assert_not_called()
    assert not workspace.exists()


@pytest.mark.parametrize("error_number", [None, errno.ENOSPC, errno.EDQUOT])
def test_setup_uses_private_probe_and_reports_storage_failures(tmp_path, monkeypatch, error_number):
    from diskbench.commands import setup

    manager = SetupManager.__new__(SetupManager)
    manager.fio_path = None
    monkeypatch.setattr(manager, "detect_system_status", lambda: {})
    fixed_file_open = Mock(side_effect=AssertionError("setup used a fixed filename"))
    monkeypatch.setattr(setup, "open", fixed_file_open, raising=False)
    temporary_file = setup.tempfile.TemporaryFile
    probe_file = Mock(side_effect=lambda **kwargs: temporary_file(dir=tmp_path, **kwargs))
    monkeypatch.setattr(setup.tempfile, "TemporaryFile", probe_file)
    sync = Mock(side_effect=OSError(error_number, "storage limit") if error_number else None)
    monkeypatch.setattr(os, "fsync", sync)

    result = manager.run_validation_tests()

    assert result["disk_access_test"] is (error_number is None)
    fixed_file_open.assert_not_called()
    probe_file.assert_called_once()
    sync.assert_called_once()
    assert not list(tmp_path.iterdir())


def test_fio_job_error_is_returned_and_owned_workspace_is_removed(runner, tmp_path, monkeypatch):
    workspace = tmp_path / "scratch"

    def fake_fio(args, *, cwd, **kwargs):
        assert Path(cwd) == workspace
        (workspace / "fio_output.json").write_text('{"jobs": [{"error": 5}]}')
        return SimpleNamespace(communicate=lambda: ("", ""), returncode=0)

    monkeypatch.setattr(subprocess, "Popen", fake_fio)
    result = runner.run_fio_test("[job]\nfilename=benchmark.dat\nsize=1G", str(workspace), 0)
    assert "failed fio job" in result["error"]
    assert not workspace.exists()


def test_runner_rejects_overlapping_runs_without_losing_the_active_process(
    runner, tmp_path, monkeypatch,
):
    workspace = tmp_path / "active"
    overlap = tmp_path / "overlap"
    config = "[job]\nsize=1M"
    process = SimpleNamespace(returncode=0)

    def communicate():
        result = runner.run_fio_test(config, str(overlap), 0)
        assert "already running" in result["error"]
        assert runner.fio_process is process
        assert not overlap.exists()
        return "", ""

    def fake_fio(args, *, cwd, **kwargs):
        if Path(cwd) == overlap:
            raise AssertionError("an overlapping run spawned fio")
        (workspace / "fio_output.json").write_text('{"jobs": [{"jobname": "active"}]}')
        return process

    process.communicate = communicate
    spawn = Mock(side_effect=fake_fio)
    monkeypatch.setattr(subprocess, "Popen", spawn)

    assert runner.run_fio_test(config, str(workspace), 0)["jobs"][0]["jobname"] == "active"
    assert runner.fio_process is None
    assert not workspace.exists()
    assert runner.run_fio_test(config, str(workspace), 0)["jobs"][0]["jobname"] == "active"
    assert spawn.call_count == 2


def test_stopping_active_fio_preserves_its_exit_status(runner, tmp_path, monkeypatch):
    workspace = tmp_path / "stopped"
    process = Mock(pid=1234, returncode=-15)
    process.poll.return_value = None

    def communicate():
        assert runner.stop_fio_test() is True
        return "", ""

    process.communicate.side_effect = communicate
    monkeypatch.setattr(subprocess, "Popen", Mock(return_value=process))
    kill = Mock()
    monkeypatch.setattr(os, "killpg", kill)
    result = runner.run_fio_test("[job]\nsize=1M", str(workspace), 0)
    assert result["return_code"] == -15
    kill.assert_called_once()
    process.wait.assert_called_once_with(timeout=5)
    assert runner.fio_process is None
    assert not workspace.exists()


def test_result_output_preserves_symlink_target_and_input(tmp_path):
    source = tmp_path / "config.fio"
    source.write_text("existing content")
    link = tmp_path / "result.json"
    link.symlink_to(source)

    with pytest.raises(ValueError, match="regular file"):
        save_results(str(link), {"result": True})
    with pytest.raises(ValueError, match="separate from the input"):
        save_results(str(source), {"result": True}, str(source))
    assert source.read_text() == "existing content"
    assert link.is_symlink()


def test_regular_result_is_replaced_only_after_successful_serialization(tmp_path):
    output = tmp_path / "result.json"
    output.write_text('{"existing": true}')
    with pytest.raises(TypeError):
        save_results(str(output), {"result": object()})
    assert json.loads(output.read_text()) == {"existing": True}
    save_results(str(output), {"result": True})
    assert json.loads(output.read_text()) == {"result": True}
    assert list(tmp_path.iterdir()) == [output]


def test_direct_fio_invalid_report_does_not_touch_existing_files(tmp_path, monkeypatch):
    bridge = FioUtilsMixin()
    bridge.logger = logging.getLogger(__name__)
    monkeypatch.setattr(bridge, "_find_fio_binary", lambda *_: "/test/fio")
    preserved = tmp_path / "direct_fio_test_1M"
    preserved.write_text("owner data")
    workspaces = []

    def fake_fio(args, *, cwd, **kwargs):
        workspace = Path(cwd)
        workspaces.append(workspace)
        assert workspace.parent == tmp_path
        assert "--filename=benchmark.dat" in args
        (workspace / "benchmark.dat").write_text("scratch")
        return SimpleNamespace(stdout="invalid JSON", stderr="", returncode=0)

    monkeypatch.setattr(subprocess, "run", fake_fio)
    result = bridge.run_direct_fio_test({"target_path": str(tmp_path), "size": "1M"})
    assert result["success"] is False
    assert result["error"] == "Invalid fio JSON results"
    assert len(workspaces) == 1 and not workspaces[0].exists()
    assert preserved.read_text() == "owner data"


@pytest.mark.parametrize("report", ["", "{}", '{"fio_results": {"jobs": [1]}}'])
def test_bridge_requires_actual_fio_results_even_with_zero_exit(report, tmp_path, monkeypatch):
    bridge = ProcessManagerMixin()
    output = tmp_path / "results.json"
    output.write_text(report)
    test = {"output_file": str(output), "status": "starting"}
    bridge.logger = logging.getLogger(__name__)
    bridge.running_tests = {"test": test}
    bridge.running_processes = {}
    bridge.diskbench_path = str(tmp_path)
    bridge._build_fio_env = lambda: {}
    bridge._save_persistent_state = Mock()
    process = SimpleNamespace(communicate=lambda **_: ("", ""), returncode=0, pid=1, poll=lambda: 0)
    monkeypatch.setattr(subprocess, "Popen", Mock(return_value=process))

    bridge._run_test_thread("test", [], 0)

    if report.startswith('{"fio_results"'):
        assert test["status"] == "completed"
        assert test["result"] == json.loads(report)
        bridge._save_persistent_state.assert_called_once()
    else:
        assert test["status"] == "failed"
        assert "result" not in test
        bridge._save_persistent_state.assert_not_called()
    assert not bridge.running_processes
