import unittest
from unittest.mock import patch

from simulator.cpu_workloads import hash_workload
from simulator.memory_workloads import MemoryWorkload
from simulator.workload_manager import WorkloadManager


class MemoryWorkloadTests(unittest.TestCase):
    def test_allocations_are_capped_and_can_be_reset(self):
        with patch("simulator.memory_workloads.MIB", 8), patch(
            "simulator.memory_workloads.MAX_RETAINED_MIB", 2
        ):
            memory = MemoryWorkload()
            self.assertEqual([memory.allocate() for _ in range(3)], [1, 2, 2])
            memory.reset()
            self.assertEqual(memory.allocate(), 1)


class WorkloadTests(unittest.IsolatedAsyncioTestCase):
    async def test_cpu_and_memory_modes(self):
        manager = WorkloadManager()
        manager.set_mode("cpu")
        result = await manager.execute()
        self.assertEqual(result["result"], hash_workload())
        manager.set_mode("leak")
        with patch("simulator.memory_workloads.MIB", 8):
            self.assertEqual((await manager.execute())["retained_mib"], 1)
            self.assertEqual((await manager.execute())["retained_mib"], 2)

    async def test_invalid_mode(self):
        with self.assertRaises(ValueError):
            WorkloadManager().set_mode("invalid")
