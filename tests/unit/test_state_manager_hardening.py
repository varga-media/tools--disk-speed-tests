"""Security and robustness hardening tests for diskbench/core/state_manager.py."""

import os
import pytest

from diskbench.core.state_manager import StateManager


@pytest.fixture
def sm(tmp_path):
    return StateManager(db_path=str(tmp_path / "state.db"))


def test_cleanup_old_tests_blocks_sql_injection_and_preserves_running_rows(sm):
    sm.save_test_start(
        "active_run",
        {"diskbench_test_type": "quick_max_mix", "params": {"disk_path": "/tmp", "size_gb": 1}},
    )
    with pytest.raises(ValueError):
        sm.cleanup_old_tests("0 days') OR 1=1 --")
    assert len(sm.get_running_tests()) == 1


@pytest.mark.parametrize("bad_days", [-1, True, False, 1.5, "7"])
def test_cleanup_old_tests_rejects_invalid_days_old(sm, bad_days):
    with pytest.raises(ValueError):
        sm.cleanup_old_tests(bad_days)


@pytest.mark.parametrize("bad_pid", [0, -1, -os.getpgid(0)])
def test_process_exists_rejects_non_positive_pids(sm, bad_pid):
    assert sm._process_exists(bad_pid) is False


def test_update_test_status_rejects_invalid_status_without_modifying_row(sm):
    sm.save_test_start(
        "run_1",
        {"diskbench_test_type": "quick_max_mix", "params": {"disk_path": "/tmp", "size_gb": 1}},
    )
    assert sm.update_test_status("run_1", "bogus_status") is False
    running = sm.get_running_tests()
    assert len(running) == 1
    assert running[0]["status"] == "running"


def test_get_running_tests_survives_corrupt_json_row(sm):
    sm.save_test_start(
        "good_run",
        {"diskbench_test_type": "quick_max_mix", "params": {"disk_path": "/tmp", "size_gb": 1}},
    )
    with sm._db() as conn:
        conn.execute(
            """
            INSERT INTO test_runs (id, status, test_type, disk_path, size_gb, metadata_json)
            VALUES (?, 'running', 'quick_max_mix', '/tmp', 1, '{corrupt')
            """,
            ("corrupt_run",),
        )
    rows = sm.get_running_tests()
    ids = {r["id"] for r in rows}
    assert ids == {"good_run", "corrupt_run"}


def test_get_test_history_survives_corrupt_json_row(sm):
    sm.save_test_start(
        "good_done",
        {"diskbench_test_type": "quick_max_mix", "params": {"disk_path": "/tmp", "size_gb": 1}},
    )
    sm.update_test_status("good_done", "completed", result_data={"ok": True})
    with sm._db() as conn:
        conn.execute(
            """
            INSERT INTO test_runs
            (id, status, test_type, disk_path, size_gb, completed_at, result_json)
            VALUES (?, 'completed', 'quick_max_mix', '/tmp', 1, CURRENT_TIMESTAMP, '{corrupt')
            """,
            ("corrupt_done",),
        )
    rows = sm.get_test_history(limit=10)
    ids = {r["id"] for r in rows}
    assert ids == {"good_done", "corrupt_done"}


@pytest.mark.parametrize("bad_limit", [-1, 0, True])
def test_get_test_history_rejects_negative_zero_and_bool_limit(sm, bad_limit):
    with pytest.raises(ValueError):
        sm.get_test_history(limit=bad_limit)
