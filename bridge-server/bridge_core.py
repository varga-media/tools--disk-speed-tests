"""DiskBenchBridge core: initialisation, state persistence, JSON extraction,
and simple delegating commands (list_disks, validate, version, etc.).
"""

import json
import logging
import os
import stat
import subprocess
import sys
import tempfile
from datetime import datetime
from threading import Lock
from typing import Dict, Any, Optional

_MAX_STATE_BYTES = 1024 * 1024


class DiskBenchBridgeCore:
    """Base class for the bridge between web GUI and diskbench."""

    def __init__(self) -> None:
        self.diskbench_path: str = os.path.join(os.path.dirname(__file__), '..', 'diskbench')
        self.running_tests: Dict[str, Any] = {}
        self.running_processes: Dict[str, subprocess.Popen] = {}
        self.test_start_lock = Lock()
        self.logger: logging.Logger = logging.getLogger(__name__)
        self._fio_checked: Optional[Dict[str, str]] = None
        self.state_file: str = '.state/diskbench_bridge_state.json'

        self._load_persistent_state()
        self._discover_orphaned_processes()

    # -----------------------------------------------------------------
    # FIO binary verification
    # -----------------------------------------------------------------
    def _verify_fio(self) -> Dict[str, str]:
        """Locate fio binary (prefer vendored) and return {'path', 'version'}."""
        if self._fio_checked:
            return self._fio_checked
        import shutil
        import platform as _platform

        try:
            repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
        except Exception:
            repo_root = os.getcwd()
        machine = _platform.machine().lower()
        arch_dir = 'arm64' if ('arm' in machine or 'aarch64' in machine) else 'x86_64'
        vendor_candidates = [
            os.path.join(repo_root, 'vendor', 'fio', 'macos', arch_dir, 'fio'),
            os.path.join(repo_root, 'vendor', 'fio', 'macos', arch_dir, 'fio-noshm'),
        ]
        fio_path = None
        for p in vendor_candidates:
            if os.path.exists(p) and os.access(p, os.X_OK):
                fio_path = p
                break
        if not fio_path:
            fio_path = shutil.which('fio')
        if not fio_path:
            raise OSError(
                'fio binary not found. Place it at vendor/fio/macos/<arch>/fio '
                'or install via Homebrew.'
            )
        try:
            version_out = subprocess.check_output(
                [fio_path, "--version"], text=True
            ).strip()
        except Exception:
            version_out = 'unknown'
        self._fio_checked = {'path': fio_path, 'version': version_out}
        return self._fio_checked

    # -----------------------------------------------------------------
    # Persistent state
    # -----------------------------------------------------------------
    def _load_persistent_state(self):
        """Load persistent test state from disk."""
        try:
            flags = os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0)
            try:
                fd = os.open(self.state_file, flags)
            except FileNotFoundError:
                self.logger.info("No persistent state file found - starting fresh")
                return
            try:
                info = os.fstat(fd)
                if not stat.S_ISREG(info.st_mode) or info.st_size > _MAX_STATE_BYTES:
                    raise ValueError("Invalid persistent state file")
                with os.fdopen(fd, 'rb', closefd=False) as f:
                    state_data = json.loads(f.read(_MAX_STATE_BYTES + 1).decode('utf-8'))
            finally:
                os.close(fd)
            raw_tests = state_data.get('running_tests', {})
            self.running_tests = {
                tid: test_info
                for tid, test_info in raw_tests.items()
                if isinstance(test_info, dict)
            }
            for test_id, test_info in self.running_tests.items():
                if test_info.get('status') == 'running':
                    test_info['status'] = 'disconnected'
                    test_info['disconnected_time'] = datetime.now().isoformat()
            self.logger.info(
                f"Loaded persistent state: {len(self.running_tests)} tests"
            )
            self._save_persistent_state()
        except Exception as e:
            self.logger.error(f"Failed to load persistent state: {e}")
            self.running_tests = {}

    def _save_persistent_state(self):
        """Save current test state to disk atomically without following symlinks."""
        tmp_path = None
        try:
            if os.path.islink(self.state_file):
                raise OSError("Refusing to overwrite symlink state file")
            state_data = {
                'running_tests': self.running_tests,
                'last_updated': datetime.now().isoformat(),
            }
            payload = json.dumps(state_data, indent=2)
            state_dir = os.path.dirname(self.state_file) or '.'
            os.makedirs(state_dir, exist_ok=True)
            fd, tmp_path = tempfile.mkstemp(prefix='.bridge_state_', suffix='.tmp', dir=state_dir)
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                f.write(payload)
            os.replace(tmp_path, self.state_file)
            tmp_path = None
        except Exception as e:
            self.logger.error(f"Failed to save persistent state: {e}")
        finally:
            if tmp_path is not None:
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass

    def _discover_orphaned_processes(self):
        """Discover and handle orphaned FIO processes on startup."""
        try:
            self.logger.info("Discovering orphaned processes on startup...")
            disconnected_tests = [
                tid for tid, info in self.running_tests.items()
                if info.get('status') == 'disconnected'
            ]
            if disconnected_tests:
                self.logger.warning(
                    f"Found {len(disconnected_tests)} disconnected tests: "
                    f"{disconnected_tests}"
                )
                orphaned_pids = self.cleanup_fio_processes()
                if orphaned_pids:
                    self.logger.info(
                        f"Cleaned up {len(orphaned_pids)} orphaned FIO processes"
                    )
                    for test_id in disconnected_tests:
                        self.running_tests[test_id]['status'] = 'stopped'
                        self.running_tests[test_id]['error'] = (
                            f'Process orphaned during server restart - cleaned up '
                            f'{len(orphaned_pids)} FIO processes'
                        )
                        self.running_tests[test_id]['end_time'] = (
                            datetime.now().isoformat()
                        )
                else:
                    for test_id in disconnected_tests:
                        self.running_tests[test_id]['status'] = 'unknown'
                        self.running_tests[test_id]['error'] = (
                            'Test status unknown after server restart'
                        )
                        self.running_tests[test_id]['end_time'] = (
                            datetime.now().isoformat()
                        )
                self._save_persistent_state()
            else:
                self.logger.info("No disconnected tests found")
        except Exception as e:
            self.logger.error(f"Error discovering orphaned processes: {e}")

    # -----------------------------------------------------------------
    # JSON extraction
    # -----------------------------------------------------------------
    def _extract_json_from_output(self, output: str) -> str:
        """Extract JSON from mixed output (logs + JSON)."""
        try:
            if not isinstance(output, str):
                return ''
            decoder = json.JSONDecoder()
            idx = output.find('{')
            extracted = None
            extracted_end = -1
            while idx != -1:
                try:
                    _, end = decoder.raw_decode(output, idx)
                    if end > extracted_end:
                        extracted = output[idx:end]
                        extracted_end = end
                    idx = output.find('{', idx + 1)
                except json.JSONDecodeError:
                    idx = output.find('{', idx + 1)
            return extracted if extracted is not None else output
        except Exception as e:
            self.logger.warning(f"Failed to extract JSON from output: {e}")
            return output

    # -----------------------------------------------------------------
    # Simple delegating commands
    # -----------------------------------------------------------------
    def list_disks(self):
        """List available disks."""
        return self.execute_diskbench_command(['--list-disks', '--json'])

    def validate_system(self):
        """Validate system requirements."""
        return self.execute_diskbench_command(['--validate', '--json'])

    def get_version(self):
        """Get diskbench version."""
        return self.execute_diskbench_command(['--version'])

    def detect_system_status(self):
        """Detect system status and FIO availability."""
        return self.execute_diskbench_command(['--detect', '--json'])

    def install_fio(self):
        """Install or fix FIO for macOS."""
        logs = []

        def log_callback(level, message):
            timestamp = datetime.now().strftime('%H:%M:%S')
            logs.append({'timestamp': timestamp, 'level': level, 'message': message})
            self.logger.info(f"[{level.upper()}] {message}")

        result = self.execute_diskbench_command(['--install', '--json'], log_callback=log_callback)
        if isinstance(result, dict):
            result['logs'] = logs
        else:
            result = {'success': False, 'error': 'Unknown result format', 'logs': logs}
        return result

    def validate_setup(self):
        """Run setup validation tests."""
        result = self.execute_diskbench_command(['--validate', '--json'])
        if not isinstance(result, dict):
            return {'success': False, 'error': 'Invalid validation result format'}
        checks = result.get('checks')
        if isinstance(checks, dict) and checks:
            tests = []
            for check_name, check_data in checks.items():
                if not isinstance(check_data, dict):
                    return {'success': False, 'error': 'Invalid validation result format'}
                tests.append({
                    'name': str(check_name).replace('_', ' ').title(),
                    'passed': check_data.get('passed', False),
                    'result': check_data.get('message', 'Unknown'),
                })
            return {
                'success': True,
                'tests': tests,
                'overall_status': result.get('overall_status', 'unknown'),
            }
        elif result.get('success') is False:
            return result
        else:
            return {'success': False, 'error': 'Invalid validation result format'}
