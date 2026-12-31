"""Member 2 - record a process and export it in one step."""
from dataclasses import dataclass
from pathlib import Path

from profiler import replay, sampler, storage


@dataclass
class Capture:
    folder: Path
    trace: Path
    stacks: Path
    flamegraph: Path
    samples: int


def capture(pid, duration=10, interval_us=10_000, base="captures", mode="wall"):
    """Record `pid` into a new timestamped folder and export stacks + flamegraph.

    Returns a Capture with the folder, the three file paths and the number of
    samples that were actually saved.
    """
    folder = storage.new_capture_dir(base)
    trace = storage.trace_path(folder)
    samples = sampler.record(pid, trace, duration=duration,
                             interval_us=interval_us, mode=mode)
    stacks = storage.stacks_path(folder)
    flamegraph = storage.flamegraph_path(folder)
    replay.to_collapsed(trace, stacks)
    replay.to_flamegraph(trace, flamegraph)
    return Capture(folder, trace, stacks, flamegraph, samples)
