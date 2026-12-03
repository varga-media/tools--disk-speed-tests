from concurrent.futures import ThreadPoolExecutor
import errno
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
from threading import Barrier
import time
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from diskbench import main as cli
from diskbench.core.fio_runner import FioRunner
from diskbench.utils import reporting
from scripts import evaluate_results


ROOT = Path(__file__).resolve().parents[2]
CONFIG = "[job]\nfilename=benchmark.dat\nsize=1M\n"
RAW_REPORT = '{"jobs":[{"read":{"bw_bytes":629145600,"lat_ns":{"mean":1000000}}}]}'


@pytest.fixture
def runner(monkeypatch):
    monkeypatch.setattr(FioRunner, "_find_fio_binary", lambda self: "/test/fio")
    return FioRunner()


@pytest.mark.parametrize(("raw", "message"), [
    (b'{"jobs": [', "JSON parsing failed"),
    (b'{"jobs":[{\nwarning: injected\n"read":{}}]}', "JSON parsing failed"),
    (b'{"jobs":[{"note":"warning: brace }", "read":{}}]}\n{}', "Extra data"),
    (b'{"jobs":[{"read":{"bw":1e999}}]}', "Non-finite"),
    (b'{"jobs":[{"read":{"bw":NaN}}]}', "Non-finite"),
    (b'{"jobs":[{"error":5,"error":0}]}', "Duplicate JSON field"),
    (b'{"jobs":[{"read":{"lat_ns":null}}]}', "Invalid fio read statistics"),
    (b'\xff', "Error reading FIO output file"),
])
def test_runner_rejects_corrupt_fio_output_and_cleans_workspace(runner, tmp_path, monkeypatch, raw, message):
    workspace = tmp_path / "scratch"

    def fake_fio(args, *, cwd, **kwargs):
        (Path(cwd) / "fio_output.json").write_bytes(raw)
        return SimpleNamespace(communicate=lambda: ("", ""), returncode=0)

    monkeypatch.setattr(subprocess, "Popen", fake_fio)
    result = runner.run_fio_test(CONFIG, str(workspace), 0)
    assert message in result["error"]
    assert not workspace.exists()
    assert runner.fio_process is None


def test_runner_keeps_valid_json_lines_containing_banner_text(runner, tmp_path, monkeypatch):
    workspace = tmp_path / "scratch"

    def fake_fio(args, *, cwd, **kwargs):
        (Path(cwd) / "fio_output.json").write_text(
            'fio-3.40\nStarting 1 job\n{\n  "fio version": "fio-3.40",\n'
            '  "jobs": [{"jobname": "warning: brace }", "read": {"bw": 1024}}]\n}\n',
            encoding="utf-8",
        )
        return SimpleNamespace(communicate=lambda: ("", ""), returncode=0)

    monkeypatch.setattr(subprocess, "Popen", fake_fio)
    result = runner.run_fio_test(CONFIG, str(workspace), 0)
    assert result["fio_version"] == "fio-3.40"
    assert result["jobs"][0]["jobname"] == "warning: brace }"
    assert result["summary"]["total_read_bw"] == 1024
    assert not workspace.exists()


def test_runner_returns_report_read_permission_error_and_cleans_workspace(runner, tmp_path, monkeypatch):
    workspace = tmp_path / "scratch"
    monkeypatch.setattr(subprocess, "Popen", lambda *args, **kwargs: SimpleNamespace(
        communicate=lambda: ("", ""), returncode=0,
    ))
    read = Mock(side_effect=PermissionError(errno.EACCES, "report denied"))
    monkeypatch.setattr(Path, "read_text", read)

    result = runner.run_fio_test(CONFIG, str(workspace), 0)

    assert "report denied" in result["error"]
    read.assert_called_once_with(encoding="utf-8-sig")
    assert not workspace.exists()


def test_runner_rejects_overlapping_run_without_losing_active_process(runner, tmp_path, monkeypatch):
    workspace = tmp_path / "scratch"
    other_workspace = tmp_path / "other"

    def communicate():
        assert runner.fio_process is process
        assert "already has an active benchmark" in runner.run_fio_test(CONFIG, str(other_workspace), 0)["error"]
        assert runner.fio_process is process
        (workspace / "fio_output.json").write_text(RAW_REPORT, encoding="utf-8")
        return "", ""

    process = SimpleNamespace(communicate=communicate, returncode=0)
    spawn = Mock(return_value=process)
    monkeypatch.setattr(subprocess, "Popen", spawn)

    assert runner.run_fio_test(CONFIG, str(workspace), 0)["summary"]["total_read_bw"] == 614400
    assert not list(tmp_path.iterdir())
    spawn.assert_called_once()


def test_runner_reaps_interrupted_child_before_removing_workspace(runner, tmp_path, monkeypatch):
    workspace = tmp_path / "scratch"
    process = Mock(pid=99999)
    process.communicate.side_effect = KeyboardInterrupt
    process.poll.return_value = None
    process.wait.side_effect = [subprocess.TimeoutExpired("fio", 5), -signal.SIGKILL]
    monkeypatch.setattr(subprocess, "Popen", Mock(return_value=process))
    signals = []

    def killpg(pid, signum):
        assert workspace.exists()
        signals.append((pid, signum))

    monkeypatch.setattr(os, "killpg", killpg)
    with pytest.raises(KeyboardInterrupt):
        runner.run_fio_test(CONFIG, str(workspace), 0)

    assert signals == [(process.pid, signal.SIGTERM), (process.pid, signal.SIGKILL)]
    assert not workspace.exists()
    process.stdout.close.assert_called_once()
    process.stderr.close.assert_called_once()
    assert runner.fio_process is None


def test_runner_preserves_scratch_when_process_cannot_be_stopped(runner, tmp_path, monkeypatch, caplog):
    workspace = tmp_path / "scratch"
    # Monitoring can configure the package logger to stop propagation to pytest.
    monkeypatch.setattr(runner.logger, "handlers", [caplog.handler])
    monkeypatch.setattr(runner.logger, "propagate", False)
    process = Mock(pid=99999)
    process.communicate.side_effect = KeyboardInterrupt
    process.poll.return_value = None
    monkeypatch.setattr(subprocess, "Popen", Mock(return_value=process))
    monkeypatch.setattr(os, "killpg", Mock(side_effect=PermissionError(errno.EPERM, "signal denied")))

    with pytest.raises(KeyboardInterrupt):
        runner.run_fio_test(CONFIG, str(workspace), 0)

    assert workspace.is_dir()
    assert "signal denied" in caplog.text
    assert "Retaining workspace" in caplog.text
    process.wait.assert_not_called()


def test_runner_blocks_new_benchmarks_until_interrupted_child_exits(runner, tmp_path, monkeypatch):
    workspace = tmp_path / "scratch"
    next_workspace = tmp_path / "next"
    interrupted = Mock(pid=99999)
    interrupted.communicate.side_effect = KeyboardInterrupt
    interrupted.poll.return_value = None

    def finish_retry(timeout):
        assert timeout == 5
        interrupted.poll.return_value = -signal.SIGTERM

    interrupted.wait.side_effect = finish_retry

    def next_report():
        (next_workspace / "fio_output.json").write_text(RAW_REPORT, encoding="utf-8")
        return "", ""

    completed = SimpleNamespace(communicate=next_report, returncode=0)
    spawn = Mock(side_effect=[interrupted, completed])
    kill = Mock(side_effect=[PermissionError(errno.EPERM, "signal denied"), None])
    monkeypatch.setattr(subprocess, "Popen", spawn)
    monkeypatch.setattr(os, "killpg", kill)

    with pytest.raises(KeyboardInterrupt):
        runner.run_fio_test(CONFIG, str(workspace), 0)

    result = runner.run_fio_test(CONFIG, str(next_workspace), 0)
    assert "previous fio process is still running" in result["error"]
    spawn.assert_called_once()
    assert workspace.is_dir()
    assert not next_workspace.exists()

    assert runner.stop_fio_test()
    assert kill.call_count == 2
    assert runner.run_fio_test(CONFIG, str(next_workspace), 0)["summary"]["total_read_bw"] == 614400
    assert spawn.call_count == 2
    assert runner.fio_process is None
    assert not next_workspace.exists()


@pytest.mark.parametrize("signum", [signal.SIGINT, signal.SIGTERM])
def test_cli_signal_reaps_real_child_and_preserves_previous_report(tmp_path, signum):
    marker = tmp_path / "ready"
    fio = tmp_path / "fake-fio"
    fio.write_text(
        f"#!{sys.executable}\n"
        "import os, signal\nfrom pathlib import Path\n"
        f"Path({str(marker)!r}).write_text(str(os.getpid()), encoding='utf-8')\n"
        "signal.pause()\n",
        encoding="utf-8",
    )
    fio.chmod(0o700)
    config = tmp_path / "config.fio"
    config.write_text(CONFIG, encoding="utf-8")
    output = tmp_path / "report.json"
    output.write_text('{"previous": true}', encoding="utf-8")
    command = [
        sys.executable, "-c",
        "import sys; from diskbench.core.fio_runner import FioRunner; "
        f"FioRunner._find_fio_binary = lambda self: {str(fio)!r}; "
        "from diskbench.main import main; sys.exit(main())",
        "--custom-config", str(config), "--disk", str(tmp_path), "--output", str(output),
    ]

    with subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as cli:
        deadline = time.monotonic() + 10
        try:
            while not (marker.exists() and marker.stat().st_size) and cli.poll() is None:
                if time.monotonic() >= deadline:
                    pytest.fail("Fake FIO child did not reach its ready marker")
                time.sleep(0.01)
            assert marker.exists(), cli.communicate(timeout=2)
            pid = int(marker.read_text(encoding="utf-8"))
            cli.send_signal(signum)
            _, stderr = cli.communicate(timeout=7)
            assert cli.returncode == 128 + signum, stderr.decode()
        finally:
            if cli.poll() is None:
                cli.terminate()
                cli.wait(timeout=7)
    with pytest.raises(ProcessLookupError):
        os.kill(pid, 0)
    assert json.loads(output.read_text(encoding="utf-8")) == {"previous": True}
    assert set(tmp_path.iterdir()) == {config, fio, marker, output}


@pytest.mark.parametrize("failure", [PermissionError(errno.EACCES, "replace denied"), KeyboardInterrupt()])
def test_atomic_export_keeps_old_report_and_removes_temp_on_replace_failure(tmp_path, monkeypatch, failure):
    output = tmp_path / "report.json"
    output.write_text('{"previous": true}', encoding="utf-8")
    monkeypatch.setattr(os, "replace", Mock(side_effect=failure))

    with pytest.raises(type(failure)):
        reporting.save_results(output, {"valid": True})

    assert output.read_text(encoding="utf-8") == '{"previous": true}'
    assert list(tmp_path.iterdir()) == [output]


@pytest.mark.parametrize("nonfinite", [float("nan"), float("inf"), float("-inf")])
def test_nonfinite_export_preserves_old_report(tmp_path, nonfinite):
    output = tmp_path / "report.json"
    output.write_text('{"previous": true}', encoding="utf-8")

    with pytest.raises(ValueError, match="Out of range"):
        reporting.save_results(output, {"values": [42, nonfinite]})

    assert output.read_text(encoding="utf-8") == '{"previous": true}'
    assert list(tmp_path.iterdir()) == [output]


def test_concurrent_publications_leave_one_complete_report(tmp_path, monkeypatch):
    output = tmp_path / "report.json"
    output.write_text('{"previous": true}', encoding="utf-8")
    ready = Barrier(3, timeout=5)
    release = Barrier(3, timeout=5)
    replace = os.replace

    def synchronize_replace(source, target):
        ready.wait()
        release.wait()
        replace(source, target)

    monkeypatch.setattr(os, "replace", synchronize_replace)
    reports = [{"source": writer, "values": [writer] * 100} for writer in (1, 2)]
    with ThreadPoolExecutor(max_workers=2) as pool:
        operations = [pool.submit(reporting.save_results, output, report) for report in reports]
        ready.wait()
        previous = json.loads(output.read_text(encoding="utf-8"))
        release.wait()
        for operation in operations:
            operation.result(timeout=5)

    assert previous == {"previous": True}
    assert json.loads(output.read_text(encoding="utf-8")) in reports
    assert list(tmp_path.iterdir()) == [output]


@pytest.mark.parametrize("problem", ["symlink", "directory", "denied-directory", "same-input"])
def test_cli_rejects_bad_report_target_before_launching_benchmark(tmp_path, monkeypatch, problem):
    config = tmp_path / "config.fio"
    config.write_text(CONFIG, encoding="utf-8")
    output = tmp_path / "report.json"
    if problem == "symlink":
        output.symlink_to(config)
    elif problem == "directory":
        output.mkdir()
    elif problem == "same-input":
        os.link(config, output)
    else:
        access = os.access
        monkeypatch.setattr(os, "access", lambda path, mode: False if path == tmp_path else access(path, mode))

    spawn = Mock(side_effect=AssertionError("Benchmark should not start"))
    monkeypatch.setattr(cli, "DiskTestCommand", spawn)
    monkeypatch.setattr(cli, "setup_logging", lambda *_: None)
    monkeypatch.setattr(cli, "validate_disk_path", lambda _: True)
    monkeypatch.setattr(cli.sys, "argv", [
        "diskbench", "--custom-config", str(config), "--disk", str(tmp_path), "--output", str(output),
    ])
    assert cli.main() == 1
    spawn.assert_not_called()
    assert config.read_text(encoding="utf-8") == CONFIG


@pytest.mark.parametrize("content", [
    '{"jobs":[]}',
    '{"jobs":[{"error":7}]}',
    '{"jobs":[{"read":{"bw":NaN}}]}',
    '{"jobs":[{"read":{"bw":-1}}]}',
    '{"jobs":[{"read":{"bw":100,"bw":200}}]}',
    '{"jobs":[{"read":{"bw":1e308}},{"read":{"bw":1e308}}]}',
    '{"fio_results":{"jobs":[{}],"summary":{"total_read_bw":800000,"avg_read_latency":"nan"}}}',
])
def test_evaluator_rejects_corrupt_data_without_publishing(tmp_path, capsys, content):
    source = tmp_path / "source.json"
    source.write_text(content, encoding="utf-8")
    output = tmp_path / "report.json"
    output.write_text("unchanged", encoding="utf-8")

    assert evaluate_results.main(["--input", str(source), "--output", str(output)]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Cannot evaluate" in captured.err
    assert output.read_text(encoding="utf-8") == "unchanged"
    assert set(tmp_path.iterdir()) == {source, output}


def test_evaluator_does_not_replace_input_alias(tmp_path, capsys):
    source = tmp_path / "source.json"
    source.write_text(RAW_REPORT, encoding="utf-8")
    hard_link = tmp_path / "report.json"
    os.link(source, hard_link)

    assert evaluate_results.main(["--input", str(source), "--output", str(hard_link)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "separate from the input" in captured.err
    assert source.samefile(hard_link)
    assert source.read_text(encoding="utf-8") == RAW_REPORT


def test_evaluator_writes_report_matching_stdout_from_arbitrary_directory(tmp_path):
    source = tmp_path / "source.json"
    source.write_text(RAW_REPORT, encoding="utf-8")
    output = tmp_path / "report.json"
    evaluated = subprocess.run(
        [sys.executable, str(ROOT / "scripts/evaluate_results.py"),
         "--input", "source.json", "--output", "report.json", "--test-type", "prores_422_real"],
        cwd=tmp_path, check=True, capture_output=True, text=True,
    )

    report = json.loads(evaluated.stdout)
    assert report["status"] == "excellent"
    assert report["metrics"]["read_bw_mb"] == 600
    assert json.loads(output.read_text(encoding="utf-8")) == report
