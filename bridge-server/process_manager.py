"""Mixin for subprocess execution, background test threads,
and orphan-process cleanup.
"""
import json, os, subprocess, sys, time
from datetime import datetime
from typing import Dict, Any, Optional, List

from diskbench.utils.reporting import benchmark_fio_report, decode_report


class ProcessManagerMixin:
    """Subprocess execution and FIO process lifecycle."""

    _ALLOWED_FIO_BINARIES = frozenset({'fio', 'fio-noshm'})

    @staticmethod
    def _is_valid_pid(pid: Any) -> bool:
        """Return True iff *pid* is a positive integer (excluding booleans)."""
        return type(pid) is int and pid > 0

    @staticmethod
    def _is_safe_kill_pid(pid: Any) -> bool:
        """Return True iff *pid* is a positive integer other than this process."""
        return type(pid) is int and pid > 0 and pid != os.getpid()

    @staticmethod
    def _extract_ps_command(parts: List[str]) -> Optional[tuple]:
        """Extract ``(executable, args)`` from a ``ps aux`` or compact ``ps`` row."""
        if len(parts) >= 11 and parts[4].isdigit() and parts[5].isdigit():
            return parts[10], parts[11:]
        for idx in range(2, len(parts)):
            token = parts[idx]
            try:
                float(token)
                continue
            except ValueError:
                return token, parts[idx + 1:]
        return None

    def execute_diskbench_command(self, args: List[str],
            estimated_duration: int = 0,
            log_callback: Optional[Any] = None) -> Dict[str, Any]:
        """Execute a diskbench command and return the result."""
        if (
            not isinstance(args, (list, tuple))
            or not all(isinstance(arg, str) and '\x00' not in arg for arg in args)
        ):
            error_msg = 'Invalid command arguments: expected list of NUL-free strings'
            if log_callback:
                log_callback('error', error_msg)
            self.logger.error(error_msg)
            return {'success': False, 'error': error_msg, 'command': ''}
        if type(estimated_duration) is not int or estimated_duration < 0:
            error_msg = 'Invalid estimated_duration: expected non-negative integer'
            if log_callback:
                log_callback('error', error_msg)
            self.logger.error(error_msg)
            return {'success': False, 'error': error_msg, 'command': ''}

        cmd: List[str] = []
        cmd_str = ''
        try:
            cmd = [sys.executable, 'main.py'] + list(args)
            if estimated_duration > 0 and '--estimated-duration' not in args:
                cmd.extend(['--estimated-duration', str(estimated_duration)])
            cmd_str = ' '.join(cmd)
            if log_callback:
                log_callback('info', f"Executing command: {cmd_str}")
                log_callback('info', f"Working directory: {self.diskbench_path}")
                log_callback('info',
                    f"Process context: Unsandboxed bridge server (PID: {os.getpid()})")
            self.logger.debug(f"Executing: {cmd_str} in {self.diskbench_path}")
            env = self._build_fio_env()
            if log_callback:
                log_callback('info', "Environment: FIO_DISABLE_SHM=1, TMPDIR=/tmp")
            timeout_seconds = self._compute_timeout(args)
            result = subprocess.run(cmd, cwd=self.diskbench_path,
                capture_output=True, text=True, timeout=timeout_seconds, env=env)
            if log_callback:
                log_callback('info', f"Command rc: {result.returncode}")
                if result.stdout:
                    log_callback('stdout', f"STDOUT:\n{result.stdout}")
                if result.stderr:
                    log_callback('stderr', f"STDERR:\n{result.stderr}")
            self.logger.info(f"Command result: returncode={result.returncode}")
            if result.stdout:
                self.logger.info(f"STDOUT: {result.stdout}")
            if result.stderr:
                self.logger.info(f"STDERR: {result.stderr}")
            if result.returncode == 0:
                stdout_clean = self._extract_json_from_output(result.stdout)
                try:
                    return json.loads(stdout_clean)
                except json.JSONDecodeError:
                    return {'success': True, 'output': stdout_clean,
                            'stderr': result.stderr, 'command': cmd_str,
                            'returncode': result.returncode}
            else:
                return {'success': False, 'error': result.stderr or result.stdout,
                        'returncode': result.returncode, 'command': cmd_str}
        except subprocess.TimeoutExpired:
            error_msg = f'Command timed out after {timeout_seconds/3600:.1f}h: {cmd_str}'
            if log_callback:
                log_callback('error', error_msg)
            self.logger.error(error_msg)
            return {'success': False, 'error': error_msg, 'command': cmd_str}
        except Exception as e:
            error_msg = f'Command execution failed: {e}'
            if log_callback:
                log_callback('error', error_msg)
            self.logger.error(error_msg)
            return {'success': False, 'error': error_msg,
                    'command': cmd_str or str(cmd)}

    # ----- FIO orphan cleanup -----
    def cleanup_fio_processes(self, test_id: Optional[str] = None) -> List[int]:
        """Terminate FIO processes using PID tracking (primary) with
        ``ps aux`` pattern matching as a fallback for true orphans.

        Args:
            test_id: If given, only clean up the process tracked for that
                     test.  If ``None``, sweep *all* tracked processes and
                     then fall back to ``ps aux`` for untracked orphans.

        Returns:
            List of PIDs that were successfully killed.
        """
        killed: List[int] = []
        try:
            # --- Primary: PID-based cleanup via self.running_processes ---
            if test_id is not None:
                # Targeted cleanup for a single test
                process = self.running_processes.get(test_id)
                if process is not None:
                    killed.extend(self._kill_tracked_process(test_id, process))
            else:
                # General sweep: iterate all tracked processes
                for tid in list(self.running_processes):
                    proc = self.running_processes.get(tid)
                    if proc is not None:
                        killed.extend(self._kill_tracked_process(tid, proc))

                # --- Fallback: ps aux pattern matching for true orphans ---
                orphan_pids = self._find_orphan_fio_pids()
                for pid in orphan_pids:
                    if pid in killed:
                        continue
                    killed.extend(self._kill_pid(pid, label="orphaned FIO"))

            if killed:
                self.logger.info(
                    f"Cleaned up {len(killed)} FIO process(es): {killed}"
                )
            return killed
        except Exception as e:
            self.logger.error(f"Error cleaning up FIO processes: {e}")
            return killed

    # ----- kill helpers -----
    def _kill_tracked_process(self, test_id: str,
                              process: subprocess.Popen) -> List[int]:
        """Terminate a tracked subprocess.Popen and remove it from the
        registry.  Returns a list containing the PID if it was killed."""
        pid = getattr(process, 'pid', None)
        result: List[int] = []
        if not self._is_safe_kill_pid(pid):
            self.logger.warning(
                f"Refusing to signal unsafe tracked PID {pid!r} for {test_id}"
            )
            self.running_processes.pop(test_id, None)
            return result
        try:
            # Check whether the process is still alive
            os.kill(pid, 0)
        except ProcessLookupError:
            self.logger.info(
                f"Tracked process for {test_id} (PID {pid}) already exited"
            )
            self.running_processes.pop(test_id, None)
            return result
        except PermissionError:
            # Process exists but we cannot signal it
            self.logger.warning(
                f"Permission denied checking PID {pid} for {test_id}"
            )
            self.running_processes.pop(test_id, None)
            return result

        self.logger.info(f"Killing tracked process for {test_id} (PID {pid})")
        result = self._kill_pid(pid, label=f"tracked[{test_id}]")
        self.running_processes.pop(test_id, None)
        return result

    @staticmethod
    def _pid_alive(pid: int) -> bool:
        """Return True if *pid* is still running."""
        if not ProcessManagerMixin._is_valid_pid(pid):
            return False
        try:
            os.kill(pid, 0)
            return True
        except (ProcessLookupError, PermissionError, OSError):
            return False

    def _kill_pid(self, pid: int, label: str = "FIO") -> List[int]:
        """Send SIGTERM, wait briefly, escalate to SIGKILL if needed.
        Returns ``[pid]`` on success or ``[]`` on failure."""
        if not self._is_safe_kill_pid(pid):
            self.logger.warning(f"Refusing to kill unsafe {label} PID {pid!r}")
            return []
        try:
            os.kill(pid, 15)  # SIGTERM
            time.sleep(2)
            if self._pid_alive(pid):
                os.kill(pid, 9)  # SIGKILL
                self.logger.info(f"Force-killed {label} PID {pid}")
            else:
                self.logger.info(f"Terminated {label} PID {pid} gracefully")
            return [pid]
        except ProcessLookupError:
            self.logger.info(f"{label} PID {pid} already exited")
            return []
        except PermissionError:
            self.logger.warning(f"Permission denied killing {label} PID {pid}")
            return []
        except OSError as e:
            self.logger.warning(f"OS error killing {label} PID {pid}: {e}")
            return []

    def _find_orphan_fio_pids(self) -> List[int]:
        """Use ``ps aux`` as a fallback to discover FIO processes that are
        not tracked in ``self.running_processes``."""
        tracked_pids = {
            p.pid for p in self.running_processes.values()
            if p is not None and self._is_valid_pid(getattr(p, 'pid', None))
        }
        try:
            result = subprocess.run(
                ['ps', 'aux'], capture_output=True, text=True, timeout=10,
            )
            if result.returncode != 0:
                return []
        except Exception as e:
            self.logger.error(f"ps aux fallback failed: {e}")
            return []

        markers = (
            'diskbench-test_', '/tmp/diskbench-', 'diskbench_', 'fio_config.ini',
        )
        orphans: List[int] = []
        seen_orphans = set()
        for line in result.stdout.split('\n'):
            parts = line.split()
            if len(parts) < 4:
                continue
            try:
                pid = int(parts[1])
            except ValueError:
                continue
            if not self._is_safe_kill_pid(pid):
                continue
            if pid in tracked_pids or pid in seen_orphans:
                continue  # already tracked or already collected
            parsed_cmd = self._extract_ps_command(parts)
            if parsed_cmd is None:
                continue
            cmd_token, cmd_args = parsed_cmd
            if os.path.basename(cmd_token) not in self._ALLOWED_FIO_BINARIES:
                continue
            args_str = ' '.join(cmd_args)
            if not any(m in args_str for m in markers):
                continue
            seen_orphans.add(pid)
            self.logger.info(f"Found untracked orphan FIO process: PID {pid}")
            orphans.append(pid)
        return orphans

    # ----- background test thread -----
    def _run_test_thread(self, test_id: str, args: List[str],
                         estimated_duration: int) -> None:
        """Run test in background thread with live progress monitoring."""
        process = None
        ti = self.running_tests[test_id]
        try:
            ti['status'] = 'running'
            ti['live_metrics'] = {}
            ti['current_phase'] = 'initializing'
            self.logger.info(f"Starting test {test_id}, est={estimated_duration}s")
            cmd = [sys.executable, 'main.py'] + args
            process = subprocess.Popen(
                cmd, cwd=self.diskbench_path, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, text=True, env=self._build_fio_env(),
                start_new_session=True)
            self.running_processes[test_id] = process
            self.logger.info(f"Test {test_id} PID: {process.pid}")
            timeout_s = estimated_duration + 120
            try:
                stdout, stderr = process.communicate(timeout=timeout_s)
                if process.returncode == 0:
                    try:
                        with open(ti['output_file'], encoding='utf-8-sig') as f:
                            result = decode_report(f.read())
                        benchmark_fio_report(result)
                    except (ValueError, RecursionError, OSError) as error:
                        self.logger.warning("Cannot load benchmark report: %s", error)
                        raise ValueError("Invalid benchmark report") from error
                    ti['result'] = result
                    ti['status'] = 'completed'
                    ti['progress'] = 100
                    ti['current_phase'] = 'completed'
                    self._save_persistent_state()
                else:
                    ti['status'] = 'failed'
                    ti['error'] = stderr or stdout or 'Unknown error'
                    ti['current_phase'] = 'failed'
                    self.logger.error(f"Test {test_id} failed: {stderr}")
            except subprocess.TimeoutExpired:
                self.logger.warning(f"Test {test_id} timed out after {timeout_s}s")
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill(); process.wait()
                ti['status'] = 'timeout'
                ti['error'] = f'Test timed out after {timeout_s} seconds'
                ti['current_phase'] = 'timeout'
        except Exception as e:
            ti['status'] = 'failed'
            ti['error'] = str(e)
            ti['current_phase'] = 'failed'
            self.logger.error(f"Exception in test {test_id}: {e}")
            if process and process.poll() is None:
                try:
                    process.terminate(); process.wait(timeout=5)
                except Exception:
                    try:
                        process.kill(); process.wait()
                    except Exception:
                        pass
        finally:
            self.running_processes.pop(test_id, None)
            ti['end_time'] = datetime.now().isoformat()
            self.logger.info(f"Test {test_id} thread completed")
