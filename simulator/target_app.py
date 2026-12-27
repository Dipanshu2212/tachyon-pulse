
import logging
import os
import time
import uuid
from simulator.workload_manager import Mode, WorkloadManager
from collections.abc import Awaitable
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from simulator.async_workloads import (
    async_io_workload,
    async_sleep_workload,
    concurrent_workload,
)
from simulator.workload_manager import Mode, WorkloadManager

logger = logging.getLogger(__name__)
manager = WorkloadManager()


@asynccontextmanager
async def lifespan(app: FastAPI):
    manager.set_mode(getattr(app.state, "initial_mode", "mixed"))
    yield


app = FastAPI(
    title="TachyonPulse Target Simulator",
    description="Workload target for performance profiling",
    version="1.0.0",
    lifespan=lifespan,
)


class ModeRequest(BaseModel):
    mode: Mode


async def timed(workload: Awaitable[Any]) -> tuple[Any, float]:
    """Await a workload and return (result, elapsed milliseconds)."""
    start = time.perf_counter()
    result = await workload
    return result, round((time.perf_counter() - start) * 1000, 3)


async def run_timed(workload: Awaitable[Any]) -> dict[str, Any]:
    result, elapsed_ms = await timed(workload)
    return {"pid": os.getpid(), "execution_time_ms": elapsed_ms, "result": result}


@app.get("/")
async def root():
    return {"application": "TachyonPulse", "status": "running", "pid": os.getpid()}


@app.get("/health")
async def health():
    return {"status": "healthy", "pid": os.getpid(), "timestamp": time.time()}


@app.get("/mode")
async def get_mode():
    return {"current_mode": manager.mode}


@app.post("/mode")
async def set_mode(request: ModeRequest):
    manager.set_mode(request.mode)
    return {"message": "Workload mode changed", "mode": manager.mode}


@app.get("/work")
async def execute_workload():
    # Read before awaiting: POST /mode may change it while the workload runs.
    mode = manager.mode
    try:
        result, elapsed_ms = await timed(manager.execute())
    except Exception as error:
        logger.exception("Workload failed in mode %s", mode)
        raise HTTPException(status_code=500, detail=str(error)) from error

    return {
        "request_id": str(uuid.uuid4()),
        "pid": os.getpid(),
        "mode": mode,
        "execution_time_ms": elapsed_ms,
        "result": result,
    }


@app.get("/async/io")
async def run_async_io():
    return await run_timed(async_io_workload())


@app.get("/async/sleep")
async def run_async_sleep():
    return await run_timed(async_sleep_workload())


@app.get("/async/concurrent")
async def run_concurrent():
    return await run_timed(concurrent_workload())
