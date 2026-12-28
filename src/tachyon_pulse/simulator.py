"""Local FastAPI workload with deterministic performance faults."""

import asyncio
from contextlib import asynccontextmanager
import os
from threading import Event, Thread
import time

from fastapi import FastAPI

PROBE_SECONDS = 0.05
MIB = 1024 * 1024


def read_setting(name: str, default: int, maximum: int) -> int:
    try:
        setting = int(os.environ.get(name, default))
    except ValueError:
        raise ValueError(f"{name} must be an integer between 0 and {maximum}") from None
    if not 0 <= setting <= maximum:
        raise ValueError(f"{name} must be an integer between 0 and {maximum}")
    return setting


def cpu_burst(seconds: float) -> None:
    deadline = time.perf_counter() + seconds
    while time.perf_counter() < deadline:
        pass


def background_worker(stop: Event, burst_ms: int, memory_mib: int) -> None:
    retained = []
    while not stop.is_set():
        cycle_end = time.monotonic() + 1.0
        if burst_ms:
            cpu_burst(burst_ms / 1000)
        if len(retained) < memory_mib:
            retained.append(bytearray(b"\x01") * MIB)
        stop.wait(max(0.0, cycle_end - time.monotonic()))


@asynccontextmanager
async def lifespan(_app: FastAPI):
    burst_ms = read_setting("PULSE_CPU_BURST_MS", default=20, maximum=250)
    memory_mib = read_setting("PULSE_MEMORY_MIB", default=0, maximum=128)
    stop = Event()
    worker = Thread(
        target=background_worker,
        args=(stop, burst_ms, memory_mib),
        name="pulse-simulator-worker",
    )
    worker.start()
    try:
        yield
    finally:
        stop.set()
        worker.join()


app = FastAPI(title="TachyonPulse simulator", lifespan=lifespan)


@app.get("/health")
async def health():
    return {"status": "ok", "pid": os.getpid()}


async def blocking_dependency() -> None:
    time.sleep(PROBE_SECONDS)


@app.get("/block")
async def block():
    await blocking_dependency()
    return {"probe": "blocking"}


@app.get("/await")
async def cooperative_wait():
    await asyncio.sleep(PROBE_SECONDS)
    return {"probe": "cooperative"}
