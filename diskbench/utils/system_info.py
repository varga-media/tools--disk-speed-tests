"""
System information utilities for diskbench helper binary.
"""

import math
import os
import platform
import subprocess
import json
import re
from typing import Dict, Any


def get_system_info() -> Dict[str, Any]:
    """
    Get comprehensive system information.

    Returns:
        Dict containing system information
    """
    info = {
        'platform': platform.system(),
        'platform_version': platform.version(),
        'platform_release': platform.release(),
        'architecture': platform.machine(),
        'processor': platform.processor(),
        'python_version': platform.python_version(),
        'hostname': platform.node()
    }

    # macOS specific information
    if platform.system() == 'Darwin':
        try:
            # Get macOS version
            result = subprocess.run(['sw_vers'], capture_output=True, text=True, timeout=10)
            if result.returncode == 0:
                sw_vers_info = {}
                for line in result.stdout.strip().split('\n'):
                    if ':' in line:
                        key, value = line.split(':', 1)
                        sw_vers_info[key.strip()] = value.strip()
                info['macos_info'] = sw_vers_info
        except (subprocess.TimeoutExpired, subprocess.SubprocessError, FileNotFoundError, UnicodeDecodeError):
            pass

        try:
            # Get hardware information
            result = subprocess.run(['system_profiler', 'SPHardwareDataType', '-json'],
                                    capture_output=True, text=True, timeout=30)
            if result.returncode == 0:
                hardware_data = json.loads(result.stdout)
                hardware_entries = (
                    hardware_data.get('SPHardwareDataType')
                    if isinstance(hardware_data, dict) else None
                )
                if (isinstance(hardware_entries, list) and hardware_entries
                        and isinstance(hardware_entries[0], dict)):
                    hardware_info = hardware_entries[0]
                    info['hardware_info'] = {
                        'model_name': hardware_info.get('machine_name', 'Unknown'),
                        'model_identifier': hardware_info.get('machine_model', 'Unknown'),
                        'processor_name': hardware_info.get('cpu_type', 'Unknown'),
                        'processor_speed': hardware_info.get('current_processor_speed', 'Unknown'),
                        'number_of_processors': hardware_info.get('number_processors', 'Unknown'),
                        'total_number_of_cores': hardware_info.get('packages', 'Unknown'),
                        'memory': hardware_info.get('physical_memory', 'Unknown'),
                        'serial_number': hardware_info.get('serial_number', 'Unknown')
                    }
        except (subprocess.TimeoutExpired, subprocess.SubprocessError, FileNotFoundError, json.JSONDecodeError, TypeError, RecursionError, UnicodeDecodeError):
            pass

    return info


def _parse_size_fallback(size_str: str) -> int:
    """
    Parse size string from df -h to bytes.
    Handles G, T, M, K, B and IEC (Gi, Ti, Mi, Ki, Bi) suffixes.
    """
    if not isinstance(size_str, str):
        return 0
    try:
        size_str = size_str.strip().upper()
        for suffix, multiplier in (
            ('TI', 1024**4), ('T', 1024**4),
            ('GI', 1024**3), ('G', 1024**3),
            ('MI', 1024**2), ('M', 1024**2),
            ('KI', 1024), ('K', 1024),
            ('BI', 1), ('B', 1),
        ):
            if size_str.endswith(suffix):
                value = float(size_str[:-len(suffix)]) * multiplier
                return int(value) if math.isfinite(value) and value >= 0 else 0
        value = int(size_str)
        return value if value >= 0 else 0
    except ValueError:
        return 0  # Return 0 if parsing fails


def _get_disk_info_fallback() -> Dict[str, Any]:
    """
    Get disk information using df and diskutil as a fallback.
    """
    disk_info = {
        'disks': [],
        'error': None
    }

    try:
        # Use df -h to get mounted volumes
        result_df = subprocess.run(['df', '-h'], capture_output=True, text=True, timeout=5)
        if result_df.returncode != 0:
            raise RuntimeError("df command failed")

        lines_df = result_df.stdout.strip().split('\n')
        mount_col = 8 if 'iused' in lines_df[0].lower() else 5

        # Parse df output (skip header)
        for line in lines_df[1:]:
            parts = line.split(None, mount_col)
            if len(parts) > mount_col:
                device = parts[0]
                size_str = parts[1]
                free_space_str = parts[3]
                mount_point = parts[mount_col]
                # file_system is not reliably available from df -h
                file_system = 'Unknown'

                # Basic check for suitability
                if mount_point and mount_point != '/' and mount_point != '/System/Volumes/Data' and size_str != '-':

                    size_bytes = _parse_size_fallback(size_str)
                    free_space_bytes = _parse_size_fallback(free_space_str)

                    # Replicate logic from _is_suitable_for_testing in list_disks.py
                    is_suitable = True
                    if not True:  # writable - assume true for mounted volumes
                        is_suitable = False
                    if free_space_bytes < 1024 * 1024 * 1024:  # 1GB minimum free space
                        is_suitable = False
                    if mount_point in ['/System', '/usr', '/bin', '/sbin']:  # Avoid system mounts
                        is_suitable = False

                    if is_suitable:
                        disk_info['disks'].append({
                            'name': os.path.basename(mount_point) or mount_point,
                            'size': size_str,  # Keep as string for display
                            'size_bytes': size_bytes,
                            'free_space': free_space_str,  # Keep as string for display
                            'free_space_bytes': free_space_bytes,
                            'mount_point': mount_point,
                            'file_system': file_system,
                            'writable': True,
                            'removable': False,  # Cannot determine reliably
                            'suitable_for_testing': True
                        })

    except Exception as e:
        disk_info['error'] = f"Fallback failed: {str(e)}"

    return disk_info


def get_disk_info() -> Dict[str, Any]:
    """
    Get disk information using system_profiler, with a fallback.
    """
    disk_info = {
        'disks': [],
        'error': None
    }

    try:
        # Get storage information with reduced timeout
        result = subprocess.run(['system_profiler', 'SPStorageDataType', '-json'],
                                capture_output=True, text=True, timeout=10)  # Reduced timeout

        if result.returncode == 0:
            storage_data = json.loads(result.stdout)
            if not isinstance(storage_data, dict):
                raise TypeError("system_profiler storage data must be an object")
            if 'SPStorageDataType' in storage_data:
                storage_entries = storage_data['SPStorageDataType']
                if not isinstance(storage_entries, list):
                    raise TypeError("system_profiler storage entries must be a list")
                for storage in storage_entries:
                    if not isinstance(storage, dict):
                        continue
                    disk_info['disks'].append({
                        'name': storage.get('_name', 'Unknown'),
                        'size': storage.get('size_in_bytes', 0),
                        'free_space': storage.get('free_space_in_bytes', 0),
                        'mount_point': storage.get('mount_point', ''),
                        'file_system': storage.get('file_system', 'Unknown'),
                        'writable': storage.get('writable', False),
                        'removable': storage.get('removable_media', False)
                    })
        else:
            # If system_profiler failed (non-zero return code), try fallback
            raise subprocess.SubprocessError("system_profiler failed with return code: " + str(result.returncode))

    except (subprocess.TimeoutExpired, subprocess.SubprocessError, FileNotFoundError, json.JSONDecodeError, TypeError, RecursionError, UnicodeDecodeError) as e:
        # If system_profiler timed out or failed, use fallback
        error_message = f"system_profiler failed ({str(e)}). Trying fallback..."
        disk_info['error'] = error_message

        fallback_result = _get_disk_info_fallback()
        disk_info['disks'] = fallback_result.get('disks', [])

        # If fallback also failed, use its error message
        if fallback_result.get('error'):
            disk_info['error'] = fallback_result.get('error')
        elif not disk_info['disks']:  # If fallback returned no disks and no error, indicate that
            disk_info['error'] = disk_info['error'] + " Fallback also returned no disks."

    return disk_info


def get_memory_info() -> Dict[str, Any]:
    """
    Get memory information.

    Returns:
        Dict containing memory information
    """
    memory_info = {
        'total': 0,
        'available': 0,
        'used': 0,
        'error': None
    }

    try:
        # Get memory information using vm_stat
        result = subprocess.run(['vm_stat'], capture_output=True, text=True, timeout=10)
        if result.returncode == 0:
            lines = result.stdout.strip().split('\n')
            page_size_match = re.search(r'page size of ([0-9]+) bytes', result.stdout, re.IGNORECASE)
            page_size = int(page_size_match.group(1)) if page_size_match and int(page_size_match.group(1)) > 0 else 4096

            # Parse vm_stat output
            stats = {}
            for line in lines[1:]:  # Skip header
                if ':' in line:
                    key, value = line.split(':', 1)
                    # Extract number from value (remove trailing period and spaces)
                    value = value.strip().rstrip('.')
                    try:
                        stats[key.strip()] = int(value)
                    except ValueError:
                        continue

            # Calculate memory values
            if 'Pages free' in stats and 'Pages active' in stats and 'Pages inactive' in stats:
                free_pages = stats.get('Pages free', 0)
                active_pages = stats.get('Pages active', 0)
                inactive_pages = stats.get('Pages inactive', 0)
                wired_pages = stats.get('Pages wired down', 0)

                memory_info['total'] = (free_pages + active_pages + inactive_pages + wired_pages) * page_size
                memory_info['available'] = free_pages * page_size
                memory_info['used'] = (active_pages + inactive_pages + wired_pages) * page_size
    except (subprocess.TimeoutExpired, subprocess.SubprocessError, FileNotFoundError) as e:
        memory_info['error'] = str(e)

    return memory_info


def get_cpu_info() -> Dict[str, Any]:
    """
    Get CPU information.

    Returns:
        Dict containing CPU information
    """
    cpu_info = {
        'cores': 0,
        'logical_cores': 0,
        'frequency': 0,
        'load_average': [],
        'error': None
    }

    try:
        # Get CPU core count
        result = subprocess.run(['sysctl', '-n', 'hw.physicalcpu'],
                                capture_output=True, text=True, timeout=5)
        if result.returncode == 0:
            cpu_info['cores'] = int(result.stdout.strip())

        result = subprocess.run(['sysctl', '-n', 'hw.logicalcpu'],
                                capture_output=True, text=True, timeout=5)
        if result.returncode == 0:
            cpu_info['logical_cores'] = int(result.stdout.strip())

        # Get CPU frequency
        result = subprocess.run(['sysctl', '-n', 'hw.cpufrequency'],
                                capture_output=True, text=True, timeout=5)
        if result.returncode == 0:
            cpu_info['frequency'] = int(result.stdout.strip())

        # Get load average
        load_avg = os.getloadavg()
        cpu_info['load_average'] = list(load_avg)

    except (subprocess.TimeoutExpired, subprocess.SubprocessError, FileNotFoundError, OSError, ValueError) as e:
        cpu_info['error'] = str(e)

    return cpu_info


def check_admin_privileges() -> bool:
    """
    Check if the current process has administrator privileges.

    Returns:
        bool: True if running with admin privileges
    """
    return os.geteuid() == 0


def get_environment_info() -> Dict[str, Any]:
    """
    Get relevant environment information.

    Returns:
        Dict containing environment information
    """
    env_info = {
        'user': os.getenv('USER', 'unknown'),
        'home': os.getenv('HOME', 'unknown'),
        'path': os.getenv('PATH', ''),
        'shell': os.getenv('SHELL', 'unknown'),
        'term': os.getenv('TERM', 'unknown'),
        'lang': os.getenv('LANG', 'unknown'),
        'is_admin': check_admin_privileges(),
        'working_directory': os.getcwd()
    }

    return env_info
