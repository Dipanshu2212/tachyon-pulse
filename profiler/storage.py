"""Member 2 - decide where each capture is stored on disk."""
from datetime import datetime
from pathlib import Path


def new_capture_dir(base="captures"):
    """Create captures/<date-time>/ and return its path."""
    folder = Path(base) / datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def trace_path(folder):
    """Where the Tachyon binary recording is saved."""
    return Path(folder) / "trace.bin"


def stacks_path(folder):
    """Where the text stack counts (collapsed format) are saved."""
    return Path(folder) / "stacks.txt"


def flamegraph_path(folder):
    """Where the interactive flame graph is saved."""
    return Path(folder) / "flamegraph.html"


def list_captures(base="captures"):
    """Return all capture folders, oldest first."""
    root = Path(base)
    if not root.is_dir():
        return []
    return sorted(path for path in root.iterdir() if path.is_dir())