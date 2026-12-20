"""Member 2 - collect raw stacks from a running CPython 3.15 process using Tachyon."""
import subprocess
import sys


def dump(pid, all_threads=True):
    """Print the current Python stack of every thread in process `pid`."""
    command = [sys.executable, "-m", "profiling.sampling", "dump"]
    if all_threads:
        command.append("--all-threads")
    command.append(str(pid))
    result = subprocess.run(command)
    if result.returncode != 0:
        raise RuntimeError(f"Tachyon could not dump PID {pid} (exit code {result.returncode})")


def record(pid, output, duration, interval_us, all_threads=True):
    """Record samples to a Tachyon binary file and return the sample count."""
    raise NotImplementedError("record() is the next step")