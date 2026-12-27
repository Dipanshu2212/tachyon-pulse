"""Member 2 - collect raw stacks from a running CPython 3.15 process using Tachyon."""
import math
from pathlib import Path
import re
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


def record(pid, output, duration, interval_us, all_threads=True, mode="wall"):
    """Record samples to a Tachyon binary file and return the sample count."""
    if mode not in ("wall", "cpu"):
        raise ValueError("Sampling mode must be wall or cpu")
    rate = max(1, round(1_000_000 / interval_us))  # microseconds -> samples per second
    seconds = max(1, math.ceil(duration))          # Tachyon accepts whole seconds only
    Path(output).parent.mkdir(parents=True, exist_ok=True)

    command = [sys.executable, "-m", "profiling.sampling", "attach",
               "--mode", mode, "--binary", "-o", str(output),
               "-r", str(rate), "-d", str(seconds)]
    if all_threads:
        command.append("--all-threads")
    command.append(str(pid))

    result = subprocess.run(command, capture_output=True, text=True)
    print(result.stdout, end="")
    print(result.stderr, end="", file=sys.stderr)
    if result.returncode != 0:
        raise RuntimeError(f"Tachyon could not record PID {pid} (exit code {result.returncode})")

    match = re.search(r"Binary profile written to .* \(([\d,]+) samples?\)", result.stdout)
    if match is None:
        raise RuntimeError("Could not find the sample count in Tachyon's output")
    return int(match.group(1).replace(",", ""))


def record_async(pid, output, duration, interval_us, include_waiting=False, flamegraph=False):
    """Record asyncio tasks (await chains) instead of raw thread stacks.

    Tachyon cannot combine --async-aware with --binary or --all-threads, so this writes
    collapsed text (or an HTML flamegraph) directly and returns the sample count.
    include_waiting=True also shows tasks that are suspended on an await.
    """
    rate = max(1, round(1_000_000 / interval_us))
    seconds = max(1, math.ceil(duration))
    Path(output).parent.mkdir(parents=True, exist_ok=True)

    command = [sys.executable, "-m", "profiling.sampling", "attach", "--async-aware",
               "--async-mode", "all" if include_waiting else "running",
               "--flamegraph" if flamegraph else "--collapsed",
               "-o", str(output), "-r", str(rate), "-d", str(seconds), str(pid)]

    result = subprocess.run(command, capture_output=True, text=True)
    print(result.stdout, end="")
    print(result.stderr, end="", file=sys.stderr)
    if result.returncode != 0:
        raise RuntimeError(f"Tachyon could not record async tasks of PID {pid} (exit code {result.returncode})")

    match = re.search(r"Captured ([\d,]+) samples?", result.stdout)
    if match is None:
        raise RuntimeError("Could not find the sample count in Tachyon's output")
    return int(match.group(1).replace(",", ""))
