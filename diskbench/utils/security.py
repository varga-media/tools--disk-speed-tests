"""
Security utilities for diskbench helper binary.
Provides input validation and sanitization functions.
"""

import math
import os
import plistlib
import re
import subprocess
from pathlib import Path
from typing import Union, List
from uuid import uuid4


def resolve_benchmark_directory(path: str) -> str:
    """Resolve a mounted macOS device alias to its filesystem, never to the device."""
    if not isinstance(path, str) or not path or "\x00" in path:
        raise ValueError("A benchmark directory is required")
    if re.fullmatch(r"/dev/disk\d+(?:s\d+)*", path):
        try:
            result = subprocess.run(
                ["diskutil", "info", "-plist", path], capture_output=True, check=True, timeout=5,
            )
            device_info = plistlib.loads(result.stdout)
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            raise ValueError("Cannot resolve the selected device to a mounted filesystem") from error
        mount = device_info.get("MountPoint") if isinstance(device_info, dict) else None
        if not isinstance(mount, str) or not os.path.isabs(mount) or not os.path.ismount(mount):
            raise ValueError("The selected device has no mounted filesystem")
        path = mount
    absolute = os.path.abspath(path)
    resolved = os.path.realpath(absolute)
    if absolute == "/Volumes" or absolute.startswith("/Volumes/"):
        volume = "/".join(absolute.split("/")[:3])
        if (volume == "/Volumes" or not os.path.ismount(volume)
                or os.path.commonpath((volume, resolved)) != volume):
            raise ValueError("The selected directory is outside a mounted volume")
    return resolved


def validate_disk_path(disk_path: str) -> bool:
    """
    Validate that a disk path is safe and accessible.

    Args:
        disk_path: Path to validate (e.g., /dev/disk1s1 or /Volumes/MyDisk)

    Returns:
        bool: True if path is valid and accessible
    """
    if not disk_path or not isinstance(disk_path, str) or '\x00' in disk_path:
        return False

    # Check for path traversal attempts before abspath collapses '..' or '~'
    if '..' in Path(disk_path).parts or disk_path.startswith('~'):
        return False

    # Normalize path
    disk_path = os.path.abspath(disk_path)

    # Allow /dev/disk* paths (raw devices)
    if disk_path.startswith('/dev/disk'):
        # Validate format: /dev/disk[0-9]+s?[0-9]*
        if re.match(r'^/dev/disk\d+s?\d*$', disk_path):
            return os.path.exists(disk_path)
        return False

    # Allow /Volumes/* paths (mounted volumes)
    if disk_path.startswith('/Volumes/'):
        return os.path.exists(disk_path) and os.path.ismount(disk_path)

    # Allow other mounted filesystems that exist
    if os.path.exists(disk_path):
        # Check if it's a mount point or a directory on a mounted filesystem
        return os.path.ismount(disk_path) or os.path.isdir(disk_path)

    return False


def sanitize_filename(filename: str) -> str:
    """
    Sanitize a filename to prevent path traversal and invalid characters.

    Args:
        filename: Filename to sanitize

    Returns:
        str: Sanitized filename
    """
    if not filename or not isinstance(filename, str):
        return "output"

    # Strip ASCII control characters (including NUL, CR, LF)
    filename = re.sub(r'[\x00-\x1f\x7f]', '', filename)

    # Remove path components
    filename = os.path.basename(filename)

    # Remove or replace dangerous characters
    filename = re.sub(r'[<>:"/\\|?*]', '_', filename)

    # Remove leading/trailing dots and spaces
    filename = filename.strip('. ')

    # Ensure it's not empty
    if not filename:
        filename = "output"

    # Limit length
    if len(filename) > 255:
        name, ext = os.path.splitext(filename)
        if len(ext) >= 255:
            filename = filename[:255]
        else:
            filename = name[: 255 - len(ext)] + ext

    return filename


def validate_fio_parameters(fio_args: List[str]) -> List[str]:
    """
    Validate and filter FIO parameters to remove dangerous options.

    Args:
        fio_args: List of FIO command-line arguments

    Returns:
        List[str]: Filtered list of safe arguments
    """
    if not fio_args or not isinstance(fio_args, list):
        return []

    # Dangerous FIO option names (normalized to lowercase with hyphens)
    dangerous_option_names = {
        'exec-prerun', 'exec-postrun',  # Command execution
        'external',                      # External programs
        'server',                        # Network server mode
        'client',                        # Network client mode
        'remote',                        # Remote execution
        'trigger',                       # Trigger commands
        'trigger-file',                  # Trigger file commands
        'trigger-cmd',                   # Trigger commands
        'trigger-remote',                # Remote trigger commands
    }

    # Dangerous normalized option-name patterns
    dangerous_name_patterns = (
        r'^exec.*',                      # Any exec parameter
        r'^.*script.*$',                 # Script execution
        r'^.*command.*$',                # Command execution
    )

    # ioengines that load or run foreign code (prefix match, fail closed)
    dangerous_ioengines = ('external', 'exec')

    filtered_args = []
    skip_next = False

    for idx, arg in enumerate(fio_args):
        if skip_next:
            skip_next = False
            continue

        if not isinstance(arg, str):
            continue

        # Reject control characters (including CR, LF, NUL)
        if any(ord(ch) < 0x20 or ord(ch) == 0x7f for ch in arg):
            continue

        # Check for shell injection attempts
        if any(char in arg for char in ['`', '$', '|', '&', ';', '>', '<']):
            continue

        if arg.startswith('--'):
            raw_opt, sep, opt_val = arg[2:].partition('=')
            norm_opt = raw_opt.lower().replace('_', '-')

            if norm_opt in dangerous_option_names or any(
                re.match(pattern, norm_opt) for pattern in dangerous_name_patterns
            ):
                if not sep and idx + 1 < len(fio_args):
                    nxt = fio_args[idx + 1]
                    if isinstance(nxt, str) and not nxt.startswith('-'):
                        skip_next = True
                continue

            # Block code-executing ioengines: external (shared library) and exec (program)
            if norm_opt == 'ioengine':
                if sep and opt_val.lower().startswith(dangerous_ioengines):
                    continue
                if not sep and idx + 1 < len(fio_args):
                    nxt = fio_args[idx + 1]
                    if isinstance(nxt, str) and nxt.lower().startswith(dangerous_ioengines):
                        skip_next = True
                        continue

        filtered_args.append(arg)

    return filtered_args


def validate_file_path(file_path: str, must_exist: bool = False, must_be_writable: bool = False) -> bool:
    """
    Validate a file path for safety and accessibility.

    Args:
        file_path: Path to validate
        must_exist: Whether the file must already exist
        must_be_writable: Whether the file/directory must be writable

    Returns:
        bool: True if path is valid
    """
    if not file_path or not isinstance(file_path, str) or '\x00' in file_path:
        return False

    # Check for path traversal before abspath collapses '..' or '~'
    if '..' in Path(file_path).parts or file_path.startswith('~'):
        return False

    # Normalize path
    file_path = os.path.abspath(file_path)

    # Check existence requirement
    if must_exist and not os.path.exists(file_path):
        return False

    # Check write permission
    if must_be_writable:
        if os.path.exists(file_path):
            return os.access(file_path, os.W_OK)
        else:
            # Check if parent directory is writable
            parent_dir = os.path.dirname(file_path)
            return os.path.exists(parent_dir) and os.access(parent_dir, os.W_OK)

    return True


def get_safe_test_directory(base_path: str, test_name: str) -> str:
    """
    Generate a safe test directory path.

    Args:
        base_path: Base directory path
        test_name: Name of the test

    Returns:
        str: Safe test directory path
    """
    # Sanitize test name
    safe_test_name = sanitize_filename(test_name)

    dir_name = f"diskbench_{safe_test_name[:80]}_{uuid4().hex}"

    # Combine with base path
    test_dir = os.path.join(base_path, dir_name)

    return os.path.abspath(test_dir)


def check_available_space(path: str, required_gb: float) -> bool:
    """
    Check if there's enough available space at the given path.

    Args:
        path: Path to check
        required_gb: Required space in GB

    Returns:
        bool: True if enough space is available
    """
    try:
        if isinstance(required_gb, bool) or not math.isfinite(required_gb) or required_gb <= 0:
            return False

        stat = os.statvfs(path)
        if stat.f_flag & os.ST_RDONLY or (stat.f_files > 0 and stat.f_favail == 0):
            return False
        available_bytes = stat.f_bavail * stat.f_frsize
        required_bytes = required_gb * 1024 * 1024 * 1024

        return available_bytes >= required_bytes
    except (OSError, AttributeError, TypeError, OverflowError):
        return False


def is_system_path(path: str) -> bool:
    """
    Check if a path is a critical system path that should not be modified.

    Args:
        path: Path to check

    Returns:
        bool: True if path is a system path
    """
    if not isinstance(path, str) or not path or '\x00' in path:
        return True

    path = os.path.realpath(path)

    system_paths = [
        '/System',
        '/usr/bin',
        '/usr/sbin',
        '/bin',
        '/sbin',
        '/etc',
        '/dev',
        '/proc',
        '/sys',
        '/var/log',
        '/Library/System',
        '/private/etc',
        '/private/var/log'
    ]

    return path == '/' or any(
        path == sys_path or path.startswith(sys_path + '/') for sys_path in system_paths
    )
