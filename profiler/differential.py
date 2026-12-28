"""Compare exclusive frame shares in two folded CPU profiles."""
from collections import Counter
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class FrameChange:
    frame: str
    before: float
    after: float

    @property
    def delta(self) -> float:
        return self.after - self.before


def read_cpu_counts(path: Path) -> Counter:
    """Read folded stacks, counting samples at the leaf frame only."""
    counts = Counter()
    with Path(path).open(encoding="utf-8") as profile:
        for number, line in enumerate(profile, 1):
            if not line.strip():
                continue
            try:
                stack, raw_count = line.strip().rsplit(maxsplit=1)
                count = int(raw_count)
            except ValueError:
                raise ValueError(f"{path}:{number}: invalid folded sample") from None
            frames = stack.split(";")
            if count <= 0 or any(not frame.strip() for frame in frames):
                raise ValueError(f"{path}:{number}: invalid frame or count")
            counts[frames[-1].strip()] += count
    if not counts:
        raise ValueError(f"{path}: profile contains no samples")
    return counts


def compare(before: Counter, after: Counter) -> list[FrameChange]:
    """Return changes in percentage points, ranked by absolute change."""
    before_total = before.total()
    after_total = after.total()
    if before_total <= 0 or after_total <= 0:
        raise ValueError("Both profiles must contain samples")
    changes = [
        FrameChange(
            frame,
            100 * before[frame] / before_total,
            100 * after[frame] / after_total,
        )
        for frame in before.keys() | after.keys()
    ]
    return sorted(changes, key=lambda change: (-abs(change.delta), change.frame))
