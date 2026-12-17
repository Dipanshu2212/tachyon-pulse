"""Member 1 – check the target before opening the Tachyon unwinder."""
import os
import sys

import psutil


def check_target(pid: int) -> psutil.Process:
    if sys.implementation.name != "cpython" or sys.version_info[:2] != (3, 15):
        raise RuntimeError("Use CPython 3.15 for both the profiler and target.")
    if not 0 < pid <= 0xFFFFFFFF or pid == os.getpid():
        raise ValueError("Provide the PID of a different, running Python process.")
    try:
        process = psutil.Process(pid)
        if not process.is_running() or process.status() == psutil.STATUS_ZOMBIE:
            raise psutil.NoSuchProcess(pid)
    except psutil.NoSuchProcess as exc:
        raise ProcessLookupError(f"Process {pid} is no longer running.") from exc
    except psutil.AccessDenied as exc:
        raise PermissionError(f"Cannot inspect process {pid}.") from exc
    # The executable's name is unreliable for embedded Python. Tachyon checks
    # interpreter compatibility when it opens the target.
    return process
