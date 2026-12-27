import asyncio
import hashlib
import random
import time
from typing import Any


def _completed(workload: str, start: float, **fields: Any) -> dict[str, Any]:
    """Build the result every workload returns."""
    return {
        "workload": workload,
        **fields,
        "execution_time_ms": round((time.perf_counter() - start) * 1000, 3),
        "status": "completed",
    }


async def async_io_workload() -> dict[str, Any]:
    """Simulate async I/O with a random 50-200 ms wait."""
    start = time.perf_counter()
    delay = random.uniform(0.05, 0.2)
    await asyncio.sleep(delay)
    return _completed("async_io", start, delay_seconds=round(delay, 4))


async def async_sleep_workload() -> dict[str, Any]:
    """Wait one second without blocking the event loop."""
    start = time.perf_counter()
    await asyncio.sleep(1)
    return _completed("async_sleep", start)


async def cpu_task(iterations: int = 10_000) -> str:
    """
    Hash repeatedly to burn CPU.

    This deliberately never awaits, so it BLOCKS the event loop while it runs,
    giving the profiler something to detect. Raise iterations for a longer block.
    """
    data = "tachyon-pulse"
    for _ in range(iterations):
        data = hashlib.sha256(data.encode()).hexdigest()
    return data[:20]


async def concurrent_workload() -> dict[str, Any]:
    """Run three I/O workloads concurrently."""
    start = time.perf_counter()
    results = await asyncio.gather(*(async_io_workload() for _ in range(3)))
    return _completed("concurrent", start, tasks_completed=len(results), results=results)


async def mixed_async_workload() -> dict[str, Any]:
    """Async I/O followed by blocking CPU hashing."""
    start = time.perf_counter()
    io_result = await async_io_workload()
    cpu_result = await cpu_task()
    return _completed("mixed_async", start, io_result=io_result, cpu_result=cpu_result)
