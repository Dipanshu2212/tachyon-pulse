"""Bounded retained allocations for the local simulator."""

MIB = 1024 * 1024
MAX_RETAINED_MIB = 96


class MemoryWorkload:
    def __init__(self):
        self._buffers: list[bytearray] = []

    def allocate(self) -> int:
        """Retain one MiB per call until the configured cap is reached."""
        if len(self._buffers) < MAX_RETAINED_MIB:
            self._buffers.append(bytearray(MIB))
        return len(self._buffers)

    def reset(self) -> None:
        self._buffers.clear()
