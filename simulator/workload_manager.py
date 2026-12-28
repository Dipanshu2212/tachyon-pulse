"""Workloads selected by the local simulator's mode endpoint."""
import asyncio
import json
import time
from typing import Literal, get_args

from .async_workloads import cpu_task, mixed_async_workload
from .memory_workloads import MemoryWorkload

Mode = Literal["idle", "cpu", "leak", "block", "json", "mixed"]


class WorkloadManager:
    def __init__(self):
        self.mode: Mode = "idle"
        self._memory = MemoryWorkload()

    def set_mode(self, mode: Mode) -> None:
        if mode not in get_args(Mode):
            raise ValueError(f"Unknown workload mode: {mode}")
        self.mode = mode

    async def execute(self) -> dict:
        mode = self.mode
        if mode == "idle":
            await asyncio.sleep(0)
            return {"workload": "idle"}
        if mode == "cpu":
            return {"workload": "cpu", "result": await cpu_task()}
        if mode == "leak":
            return {"workload": "leak", "retained_mib": self._memory.allocate()}
        if mode == "block":
            time.sleep(0.05)
            return {"workload": "block", "delay_ms": 50}
        if mode == "json":
            payload = json.dumps([{"item": i, "quantity": i % 10} for i in range(1000)])
            return {"workload": "json", "items": len(json.loads(payload))}
        return await mixed_async_workload()
