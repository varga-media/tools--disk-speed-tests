"""
FIO runner for diskbench helper binary - prefers vendored FIO for offline use, falls back to Homebrew/PATH.
"""

import logging
import subprocess
import os
import json
import re
import shutil
import signal
from threading import Lock
from typing import Dict, Any, Optional, List
from pathlib import Path
import platform

from diskbench.utils.reporting import decode_report, validate_fio_jobs
from diskbench.utils.security import check_available_space, resolve_benchmark_directory

from .exceptions import FIOExecutionError
from .fio_config import validate_job_file

logger = logging.getLogger(__name__)

class FioRunner:
    """Manages FIO execution and result processing - prefers vendored FIO (offline)."""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.fio_path = self._find_fio_binary()
        self.fio_process = None
        self._run_lock = Lock()
    
    def _vendor_fio_candidates(self) -> List[str]:
        """Compute possible vendored FIO binary paths for current architecture."""
        try:
            repo_root = Path(__file__).resolve().parents[2]
        except Exception:
            repo_root = Path.cwd()
        machine = platform.machine().lower()
        arch_dir = 'arm64' if 'arm' in machine or 'aarch64' in machine else 'x86_64'
        return [
            str(repo_root / 'vendor' / 'fio' / 'macos' / arch_dir / 'fio'),
            str(repo_root / 'vendor' / 'fio' / 'macos' / arch_dir / 'fio-noshm'),
        ]

    def _find_fio_binary(self) -> Optional[str]:
        """Find optimal FIO binary - prefer vendored and no-SHM versions for macOS compatibility."""
        
        # Priority: vendor → noshm → Homebrew → PATH
        fio_candidates = []
        fio_candidates.extend(self._vendor_fio_candidates())
        fio_candidates.extend([
            '/usr/local/bin/fio-noshm',   # Compiled no-SHM version (Intel path)
            '/opt/homebrew/bin/fio-noshm',# Compiled no-SHM version (Apple Silicon path)
            '/opt/homebrew/bin/fio',      # Apple Silicon Homebrew (standard)
            '/usr/local/bin/fio',         # Intel Homebrew (standard)
        ])
        
        for fio_path in fio_candidates:
            if os.path.exists(fio_path) and os.access(fio_path, os.X_OK):
                if any(tag in fio_path for tag in ['nosmh', 'noshm']):
                    self.logger.info(f"✅ Found macOS-compatible no-SHM FIO at: {fio_path}")
                elif '/vendor/' in fio_path:
                    self.logger.info(f"✅ Found vendored FIO (offline) at: {fio_path}")
                else:
                    self.logger.info(f"⚠️ Found standard FIO at: {fio_path} (may have SHM issues)")
                return fio_path
        
        # System PATH FIO (backup for other installations)
        try:
            result = subprocess.run(['which', 'fio'], capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                fio_path = result.stdout.strip()
                # Only accept if it's not already checked above
                if fio_path not in fio_candidates:
                    self.logger.info(f"Found system FIO at: {fio_path}")
                    return fio_path
        except Exception:
            pass
        
        self.logger.error("❌ FIO not found. Options:")
        self.logger.error("  • Place a macOS FIO binary at vendor/fio/macos/<arch>/fio (preferred for offline)")
        self.logger.error("  • Or install with Homebrew: brew install fio")
        return None
    
    def get_fio_status(self) -> Dict[str, Any]:
        """Get FIO availability status."""
        if not self.fio_path:
            return {
                'available': False,
                'error': 'FIO binary not found',
                'path': None,
                'version': None
            }
        
        try:
            result = subprocess.run([self.fio_path, '--version'], 
                                  capture_output=True, text=True, timeout=10)
            if result.returncode == 0:
                version = result.stdout.strip().split('\n')[0]
                return {
                    'available': True,
                    'error': None,
                    'path': self.fio_path,
                    'version': version
                }
        except Exception as e:
            return {
                'available': False,
                'error': f'Failed to get FIO version: {e}',
                'path': self.fio_path,
                'version': None
            }
        
        return {
            'available': False,
            'error': 'FIO execution failed',
            'path': self.fio_path,
            'version': None
        }
    
    
    def run_fio_test(self, config_content: str, test_directory: str, 
                     estimated_duration: int, progress_callback=None) -> Optional[Dict[str, Any]]:
        """
        Run FIO test with given configuration and retry logic.
        
        Args:
            config_content: FIO configuration content
            test_directory: Directory for test files
            estimated_duration: Estimated test duration in seconds
            progress_callback: Optional callback for progress updates
        
        Returns:
            Test results or None on error
        
        Raises:
            FIOExecutionError: When FIO execution fails after retries
        """
        if not self.fio_path:
            raise FIOExecutionError("FIO binary not available", context={'fio_path': self.fio_path})
        
        if not self._run_lock.acquire(blocking=False):
            return {'error': 'This FIO runner already has an active benchmark'}

        owns_directory = False
        process = None
        communicated = False
        retain_process = False
        try:
            if self.fio_process is not None and self.fio_process.poll() is None:
                return {'error': 'A previous fio process is still running'}
            self.fio_process = None
            data_bytes = validate_job_file(config_content)
            test_directory = os.path.abspath(test_directory)
            parent = resolve_benchmark_directory(os.path.dirname(test_directory))
            test_directory = os.path.join(parent, os.path.basename(test_directory))
            if not check_available_space(parent, data_bytes / 1024**3 + 1):
                raise ValueError("Insufficient writable space for fio job files and 1 GiB reserve")
            os.mkdir(test_directory, mode=0o700)
            owns_directory = True
            
            # Write config file
            config_file = os.path.join(test_directory, 'fio_config.ini')
            with open(config_file, 'w') as f:
                f.write(config_content)
            
            # Prepare FIO command
            output_file = os.path.join(test_directory, 'fio_output.json')
            cmd = [
                self.fio_path,
                '--output-format=json',
                f'--output={output_file}',
                config_file
            ]
            
            self.logger.info(f"Running FIO command: {' '.join(cmd)}")
            
            # Run FIO with clean environment - ensure macOS SHM disabled and vendor PATH precedence
            env = os.environ.copy()
            env['FIO_DISABLE_SHM'] = '1'
            try:
                repo_root = Path(__file__).resolve().parents[2]
                machine = platform.machine().lower()
                arch_dir = 'arm64' if 'arm' in machine or 'aarch64' in machine else 'x86_64'
                vendor_path = str(repo_root / 'vendor' / 'fio' / 'macos' / arch_dir)
                env['PATH'] = f"{vendor_path}:/opt/homebrew/bin:/usr/local/bin:{env.get('PATH','')}"
            except Exception:
                env['PATH'] = f"/opt/homebrew/bin:/usr/local/bin:{env.get('PATH','')}"
            
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env=env,
                cwd=test_directory,
                start_new_session=True # Start in a new process group
            )
            
            self.fio_process = process
            stdout, stderr = process.communicate()
            communicated = True
            
            if process.returncode != 0:
                error_msg = f"FIO failed with return code {process.returncode}"
                if stderr:
                    error_msg += f". Error: {stderr}"
                
                self.logger.error(f"FIO failed: {stderr}")
                return {
                    'error': error_msg,
                    'fio_stdout': stdout,
                    'fio_stderr': stderr,
                    'return_code': process.returncode
                }
            
            diagnostics = {'fio_stdout': stdout, 'fio_stderr': stderr}
            try:
                content = Path(output_file).read_text(encoding="utf-8-sig")
            except FileNotFoundError:
                return {'error': 'FIO output file not found', **diagnostics}
            except (OSError, UnicodeError) as error:
                return {'error': f'Error reading FIO output file: {error}', **diagnostics}

            try:
                fio_results = self._decode_fio_report(self._clean_json_output(content))
            except json.JSONDecodeError as error:
                return {
                    'error': f'JSON parsing failed: {error.msg}',
                    'json_error_line': error.lineno,
                    'json_error_column': error.colno,
                    **diagnostics,
                }
            except (ValueError, RecursionError) as error:
                return {'error': f'Invalid FIO report: {error}', **diagnostics}

            return self._process_fio_results(fio_results)

        except Exception as error:
            message = f"Error running FIO test: {error}"
            self.logger.error(message)
            return {'error': message, 'exception': str(error)}
        finally:
            try:
                if process is not None and not communicated:
                    retain_process = process.poll() is None and not self._stop_process(process)
                    if retain_process:
                        owns_directory = False
                        self.logger.warning("Retaining workspace while FIO may still be running: %s", test_directory)
                    for stream in (process.stdout, process.stderr):
                        if stream is not None:
                            stream.close()
                if owns_directory:
                    shutil.rmtree(test_directory)
            except OSError as error:
                self.logger.warning("Failed to clean up FIO test: %s", error)
            finally:
                if process is not None and not retain_process:
                    self.fio_process = None
                self._run_lock.release()

    def stop_fio_test(self):
        """Terminate the running FIO process without clearing the active run."""
        process = self.fio_process
        if process is None or process.poll() is not None:
            return False
        return self._stop_process(process)

    def _stop_process(self, process):
        for signum in (signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(process.pid, signum)
            except ProcessLookupError:
                # The child can exit between poll() and killpg().
                pass
            except OSError as error:
                self.logger.error("Error stopping FIO process %s: %s", process.pid, error)
                return False
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                continue
            return True
        self.logger.error("FIO process %s did not exit after SIGKILL", process.pid)
        return False

    @staticmethod
    def _decode_fio_report(content: str) -> dict:
        report = decode_report(content)
        validate_fio_jobs(report)
        return report

    def _process_fio_results(self, fio_results: Dict[str, Any]) -> Dict[str, Any]:
        """Process raw FIO results into structured format."""
        try:
            processed = {
                'fio_version': fio_results.get('fio version', 'unknown'),
                'timestamp': fio_results.get('timestamp', 0),
                'jobs': [],
                'summary': {},
'engine': 'vendor_fio' if (self.fio_path and '/vendor/' in self.fio_path) else 'homebrew_fio'
            }
            
            # Process each job
            for job in fio_results.get('jobs', []):
                job_result = {
                    'jobname': job.get('jobname', 'unknown'),
                    'read': self._extract_io_stats(job.get('read', {})),
                    'write': self._extract_io_stats(job.get('write', {})),
                    'trim': self._extract_io_stats(job.get('trim', {})),
                    'sync': job.get('sync', {}),
                    'job_runtime': job.get('job_runtime', 0),
                    'usr_cpu': job.get('usr_cpu', 0),
                    'sys_cpu': job.get('sys_cpu', 0),
                    'ctx': job.get('ctx', 0),
                    'majf': job.get('majf', 0),
                    'minf': job.get('minf', 0)
                }
                processed['jobs'].append(job_result)
            
            # Calculate summary statistics
            processed['summary'] = self._calculate_summary(processed['jobs'])
            
            return processed
            
        except Exception as e:
            self.logger.error(f"Error processing FIO results: {e}")
            return {'error': str(e)}
    
    def _extract_io_stats(self, io_data: Dict[str, Any]) -> Dict[str, Any]:
        """Extract I/O statistics from FIO job data with backward-compatibility for newer FIO JSON fields."""
        if not isinstance(io_data, dict):
            io_data = {}
        # FIO 3.35+ has switched from KiB/s ``bw`` to bytes/s ``bw_bytes``
        bw_bytes = io_data.get('bw_bytes', 0)
        bw_kib = io_data.get('bw', 0)
        if (
            (not bw_kib or bw_kib == 0)
            and isinstance(bw_bytes, (int, float))
            and not isinstance(bw_bytes, bool)
            and bw_bytes
        ):
            # Convert bytes/s -> KiB/s to keep existing logic untouched
            bw_kib = bw_bytes / 1024

        return {
            'io_bytes': io_data.get('io_bytes', 0),
            'io_kbytes': io_data.get('io_kbytes', 0),
            'bw_bytes': bw_bytes,
            'bw': bw_kib,
            'iops': io_data.get('iops', io_data.get('iops_mean', 0)),
            'runtime': io_data.get('runtime', 0),
            'total_ios': io_data.get('total_ios', 0),
            'short_ios': io_data.get('short_ios', 0),
            'drop_ios': io_data.get('drop_ios', 0),
            'slat_ns': io_data.get('slat_ns', {}),
            'clat_ns': io_data.get('clat_ns', {}),
            'lat_ns': io_data.get('lat_ns', {}),
            'bw_min': io_data.get('bw_min', 0),
            'bw_max': io_data.get('bw_max', 0),
            'bw_agg': io_data.get('bw_agg', 0),
            'bw_mean': io_data.get('bw_mean', bw_kib),
            'bw_dev': io_data.get('bw_dev', 0)
        }
    
    def _calculate_summary(self, jobs: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Calculate summary statistics across all jobs with defensive error handling."""
        if not jobs or not isinstance(jobs, list):
            return {
                'total_read_iops': 0,
                'total_write_iops': 0,
                'total_read_bw': 0,
                'total_write_bw': 0,
                'avg_read_latency': 0,
                'avg_write_latency': 0,
                'total_runtime': 0
            }

        summary = {
            'total_read_iops': 0,
            'total_write_iops': 0,
            'total_read_bw': 0,
            'total_write_bw': 0,
            'avg_read_latency': 0,
            'avg_write_latency': 0,
            'total_runtime': 0
        }

        read_latencies: List[float] = []
        write_latencies: List[float] = []

        def _num(val: Any) -> float:
            return val if isinstance(val, (int, float)) and not isinstance(val, bool) else 0

        for job in jobs:
            if not isinstance(job, dict):
                continue
            read_stats = job.get('read') if isinstance(job.get('read'), dict) else {}
            write_stats = job.get('write') if isinstance(job.get('write'), dict) else {}

            # ---- IOPS ----
            summary['total_read_iops'] += _num(read_stats.get('iops', 0))
            summary['total_write_iops'] += _num(write_stats.get('iops', 0))

            # ---- Bandwidth (KiB/s) ----
            def _bw(io: Dict[str, Any]):
                bw = _num(io.get('bw', 0))
                if not bw or bw == 0:
                    bw = _num(io.get('bw_bytes', 0)) / 1024  # bytes/s → KiB/s
                return bw

            summary['total_read_bw'] += _bw(read_stats)
            summary['total_write_bw'] += _bw(write_stats)

            # ---- Runtime ----
            summary['total_runtime'] = max(summary['total_runtime'], _num(job.get('job_runtime', 0)))

            # ---- Latency (ns) ----
            read_lat_ns = read_stats.get('lat_ns')
            write_lat_ns = write_stats.get('lat_ns')
            read_lat = read_lat_ns.get('mean', 0) if isinstance(read_lat_ns, dict) else 0
            write_lat = write_lat_ns.get('mean', 0) if isinstance(write_lat_ns, dict) else 0

            if isinstance(read_lat, (int, float)) and not isinstance(read_lat, bool) and read_lat > 0:
                read_latencies.append(read_lat)
            if isinstance(write_lat, (int, float)) and not isinstance(write_lat, bool) and write_lat > 0:
                write_latencies.append(write_lat)

        # Average latencies -> ms
        if read_latencies:
            summary['avg_read_latency'] = sum(read_latencies) / len(read_latencies) / 1_000_000
        if write_latencies:
            summary['avg_write_latency'] = sum(write_latencies) / len(write_latencies) / 1_000_000

        return summary
    
    @staticmethod
    def _clean_json_output(content: str) -> str:
        """Strip known leading FIO banners while keeping the JSON body intact."""
        lines = content.splitlines(keepends=True)
        for index, line in enumerate(lines):
            if line.strip() and not re.fullmatch(
                r"fio-[0-9][\w.+-]*|Starting [0-9]+ (?:jobs?|process(?:es)?|threads?)",
                line.strip(),
            ):
                return "".join(lines[index:])
        return ""
