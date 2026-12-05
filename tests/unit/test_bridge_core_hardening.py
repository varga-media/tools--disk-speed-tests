"""Hardening regression tests for bridge-server/bridge_core.py."""

import importlib.util
import json
import os
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
BRIDGE_CORE_PATH = ROOT / "bridge-server" / "bridge_core.py"


def _load_bridge_core():
    spec = importlib.util.spec_from_file_location("bridge_core_under_test", BRIDGE_CORE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _make_bridge(state_file: Path):
    mod = _load_bridge_core()
    bridge = mod.DiskBenchBridgeCore.__new__(mod.DiskBenchBridgeCore)
    bridge.running_tests = {}
    bridge.running_processes = {}
    bridge.logger = mod.logging.getLogger("test_bridge_core_hardening")
    bridge.state_file = str(state_file)
    return bridge


def test_load_persistent_state_refuses_symlink_without_overwriting_target(tmp_path):
    target = tmp_path / "secret_target.json"
    original = json.dumps({"running_tests": {"t1": {"status": "running"}}})
    target.write_text(original, encoding="utf-8")
    link = tmp_path / "state.json"
    os.symlink(target, link)

    bridge = _make_bridge(link)
    bridge._load_persistent_state()

    assert bridge.running_tests == {}
    assert target.read_text(encoding="utf-8") == original


def test_load_persistent_state_rejects_oversized_state_file_before_decoding(tmp_path):
    big = tmp_path / "oversized_state.json"
    big.write_text(
        json.dumps({"running_tests": {"t1": {"status": "completed", "pad": "a" * (1100 * 1024)}}}),
        encoding="utf-8",
    )

    bridge = _make_bridge(big)
    bridge._load_persistent_state()

    assert bridge.running_tests == {}


def test_load_persistent_state_rejects_non_regular_directory_state_path(tmp_path, caplog):
    state_dir = tmp_path / "state_dir"
    state_dir.mkdir()

    bridge = _make_bridge(state_dir)
    with caplog.at_level("ERROR", logger="test_bridge_core_hardening"):
        bridge._load_persistent_state()

    assert bridge.running_tests == {}
    assert "Invalid persistent state file" in caplog.text


def test_load_persistent_state_preserves_valid_entries_when_corrupt_entry_present(tmp_path):
    state = tmp_path / "state.json"
    state.write_text(
        json.dumps({
            "running_tests": {
                "good_test": {"status": "running"},
                "corrupt_entry": "not-a-dict",
            }
        }),
        encoding="utf-8",
    )

    bridge = _make_bridge(state)
    bridge._load_persistent_state()

    assert "good_test" in bridge.running_tests
    assert bridge.running_tests["good_test"]["status"] == "disconnected"
    assert "corrupt_entry" not in bridge.running_tests


def test_save_persistent_state_refuses_to_overwrite_symlink_target(tmp_path):
    target = tmp_path / "victim.txt"
    target.write_text("DO_NOT_OVERWRITE", encoding="utf-8")
    link = tmp_path / "state.json"
    os.symlink(target, link)

    bridge = _make_bridge(link)
    bridge.running_tests = {"t1": {"status": "running"}}
    bridge._save_persistent_state()

    assert target.read_text(encoding="utf-8") == "DO_NOT_OVERWRITE"


def test_save_persistent_state_does_not_truncate_existing_state_on_serialization_error(tmp_path):
    state = tmp_path / "state.json"
    valid_before = json.dumps({"running_tests": {"ok": {"status": "completed"}}})
    state.write_text(valid_before, encoding="utf-8")

    bridge = _make_bridge(state)
    bridge.running_tests = {"bad": {"unserializable": object()}}
    bridge._save_persistent_state()

    assert state.read_text(encoding="utf-8") == valid_before


def test_save_persistent_state_handles_bare_relative_filename(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    bridge = _make_bridge(Path("bare_state.json"))
    bridge.running_tests = {"t1": {"status": "completed"}}
    bridge._save_persistent_state()

    saved = json.loads((tmp_path / "bare_state.json").read_text(encoding="utf-8"))
    assert saved["running_tests"]["t1"]["status"] == "completed"


def test_extract_json_from_output_skips_preceding_log_with_braces(tmp_path):
    bridge = _make_bridge(tmp_path / "state.json")
    mixed = 'INFO: mount options={rw,noatime}\n{"success": true, "disks": [{"path": "/dev/disk2"}]}\n'
    extracted = bridge._extract_json_from_output(mixed)
    assert json.loads(extracted) == {"success": True, "disks": [{"path": "/dev/disk2"}]}


def test_extract_json_from_output_handles_unbalanced_brace_inside_json_string(tmp_path):
    bridge = _make_bridge(tmp_path / "state.json")
    mixed = 'INFO start\n{"message": "open { brace inside string", "ok": true}\nINFO done {summary}\n'
    extracted = bridge._extract_json_from_output(mixed)
    assert json.loads(extracted) == {"message": "open { brace inside string", "ok": True}


def test_extract_json_from_output_handles_non_string_input(tmp_path):
    bridge = _make_bridge(tmp_path / "state.json")
    assert bridge._extract_json_from_output(None) == ""
