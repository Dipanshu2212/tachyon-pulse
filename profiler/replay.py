"""Member 2 - turn a saved Tachyon binary recording into readable output."""
from pathlib import Path
import re
import subprocess
import sys


def _replay(binary, output, format_flag):
    """Run `profiling.sampling replay` and return how many samples it replayed."""
    binary = Path(binary)
    if not binary.is_file():
        raise FileNotFoundError(f"Recording not found: {binary}")
    Path(output).parent.mkdir(parents=True, exist_ok=True)

    command = [sys.executable, "-m", "profiling.sampling", "replay",
               format_flag, "-o", str(output), str(binary)]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"Tachyon could not replay {binary}: {result.stderr.strip()}")

    match = re.search(r"Replayed ([\d,]+) samples?", result.stdout)
    if match is None:
        raise RuntimeError("Could not find the sample count in Tachyon's output")
    return int(match.group(1).replace(",", ""))


def to_collapsed(binary, output):
    """Save text stack counts (one line per unique stack) and return the sample count."""
    return _replay(binary, output, "--collapsed")


def to_flamegraph(binary, output):
    """Save an interactive flame graph (HTML) and return the sample count."""
    return _replay(binary, output, "--flamegraph")