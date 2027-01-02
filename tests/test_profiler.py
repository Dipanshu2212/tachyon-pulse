"""Unit tests for sampler, storage and replay. Tachyon is mocked, so no sudo is needed."""
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from profiler import replay, sampler, storage


def finished(stdout="", returncode=0, stderr=""):
    return subprocess.CompletedProcess([], returncode, stdout, stderr)


class DumpTests(unittest.TestCase):
    def test_all_threads_flag_and_pid(self):
        with mock.patch.object(sampler.subprocess, "run", return_value=finished()) as run:
            sampler.dump(123, all_threads=True)
        command = run.call_args.args[0]
        self.assertEqual(command[-2:], ["--all-threads", "123"])
        self.assertIn("dump", command)

    def test_main_thread_only_omits_flag(self):
        with mock.patch.object(sampler.subprocess, "run", return_value=finished()) as run:
            sampler.dump(123, all_threads=False)
        self.assertNotIn("--all-threads", run.call_args.args[0])

    def test_failure_raises(self):
        with mock.patch.object(sampler.subprocess, "run", return_value=finished(returncode=1)):
            with self.assertRaises(RuntimeError):
                sampler.dump(123)


class RecordTests(unittest.TestCase):
    OUTPUT = "Captured 1,000 samples in 10.00 seconds\nBinary profile written to x.bin (971 samples)\n"

    def run_record(self, **overrides):
        arguments = dict(pid=42, output="x/trace.bin", duration=10, interval_us=10_000)
        arguments.update(overrides)
        with tempfile.TemporaryDirectory() as folder:
            arguments["output"] = str(Path(folder) / "sub" / "trace.bin")
            with mock.patch.object(sampler.subprocess, "run", return_value=finished(self.OUTPUT)) as run:
                count = sampler.record(**arguments)
            return count, run.call_args.args[0]

    def test_returns_saved_count_not_captured_count(self):
        count, _ = self.run_record()
        self.assertEqual(count, 971)

    def test_cpu_mode_is_passed_to_tachyon(self):
        _, command = self.run_record(mode="cpu")
        self.assertEqual(command[command.index("--mode") + 1], "cpu")

    def test_unknown_mode_is_rejected_before_running_tachyon(self):
        with mock.patch.object(sampler.subprocess, "run") as run:
            with self.assertRaises(ValueError):
                sampler.record(42, "x.bin", duration=1, interval_us=10_000, mode="turbo")
        run.assert_not_called()

    def test_main_thread_only_omits_all_threads_flag(self):
        _, command = self.run_record(all_threads=False)
        self.assertNotIn("--all-threads", command)

    def test_interval_is_converted_to_rate(self):
        _, command = self.run_record(interval_us=10_000)
        self.assertEqual(command[command.index("-r") + 1], "100")

    def test_duration_is_rounded_up_to_whole_seconds(self):
        _, command = self.run_record(duration=1.2)
        self.assertEqual(command[command.index("-d") + 1], "2")

    def test_uses_wall_mode_and_binary_format(self):
        _, command = self.run_record()
        self.assertEqual(command[command.index("--mode") + 1], "wall")
        self.assertIn("--binary", command)

    def test_failure_raises(self):
        with tempfile.TemporaryDirectory() as folder:
            with mock.patch.object(sampler.subprocess, "run", return_value=finished(returncode=1)):
                with self.assertRaises(RuntimeError):
                    sampler.record(1, Path(folder) / "t.bin", 1, 10_000)

    def test_missing_sample_count_raises(self):
        with tempfile.TemporaryDirectory() as folder:
            with mock.patch.object(sampler.subprocess, "run", return_value=finished("no numbers here")):
                with self.assertRaises(RuntimeError):
                    sampler.record(1, Path(folder) / "t.bin", 1, 10_000)


class RecordAsyncTests(unittest.TestCase):
    def command_for(self, **options):
        with tempfile.TemporaryDirectory() as folder:
            with mock.patch.object(sampler.subprocess, "run",
                                   return_value=finished("Captured 500 samples in 5.00 seconds\n")) as run:
                count = sampler.record_async(7, Path(folder) / "a.txt", 5, 10_000, **options)
        self.assertEqual(count, 500)
        return run.call_args.args[0]

    def test_async_aware_collapsed_by_default(self):
        command = self.command_for()
        self.assertIn("--async-aware", command)
        self.assertIn("--collapsed", command)
        self.assertEqual(command[command.index("--async-mode") + 1], "running")

    def test_never_combines_incompatible_flags(self):
        # Tachyon rejects --async-aware together with --binary or --all-threads.
        command = self.command_for()
        self.assertNotIn("--binary", command)
        self.assertNotIn("--all-threads", command)

    def test_include_waiting_and_flamegraph(self):
        command = self.command_for(include_waiting=True, flamegraph=True)
        self.assertEqual(command[command.index("--async-mode") + 1], "all")
        self.assertIn("--flamegraph", command)
        self.assertNotIn("--collapsed", command)


class StorageTests(unittest.TestCase):
    def test_new_capture_dir_is_created_under_base(self):
        with tempfile.TemporaryDirectory() as base:
            folder = storage.new_capture_dir(base)
            self.assertTrue(folder.is_dir())
            self.assertEqual(folder.parent, Path(base))

    def test_file_names(self):
        self.assertEqual(storage.trace_path("c").name, "trace.bin")
        self.assertEqual(storage.stacks_path("c").name, "stacks.txt")
        self.assertEqual(storage.flamegraph_path("c").name, "flamegraph.html")

    def test_list_captures(self):
        with tempfile.TemporaryDirectory() as base:
            self.assertEqual(storage.list_captures(Path(base) / "missing"), [])
            (Path(base) / "b").mkdir()
            (Path(base) / "a").mkdir()
            (Path(base) / "file.bin").write_bytes(b"x")
            self.assertEqual([p.name for p in storage.list_captures(base)], ["a", "b"])


class ReplayTests(unittest.TestCase):
    def test_missing_recording_raises(self):
        with self.assertRaises(FileNotFoundError):
            replay.to_collapsed("/no/such/file.bin", "out.txt")

    def test_collapsed_and_flamegraph_flags(self):
        with tempfile.TemporaryDirectory() as folder:
            binary = Path(folder) / "t.bin"
            binary.write_bytes(b"x")
            with mock.patch.object(replay.subprocess, "run",
                                   return_value=finished("Replayed 968 samples\n")) as run:
                self.assertEqual(replay.to_collapsed(binary, Path(folder) / "o" / "s.txt"), 968)
                self.assertIn("--collapsed", run.call_args.args[0])
                self.assertEqual(replay.to_flamegraph(binary, Path(folder) / "o" / "f.html"), 968)
                self.assertIn("--flamegraph", run.call_args.args[0])

    def test_tachyon_failure_raises(self):
        with tempfile.TemporaryDirectory() as folder:
            binary = Path(folder) / "t.bin"
            binary.write_bytes(b"x")
            with mock.patch.object(replay.subprocess, "run", return_value=finished(returncode=1, stderr="bad")):
                with self.assertRaises(RuntimeError):
                    replay.to_collapsed(binary, Path(folder) / "s.txt")




class CaptureTests(unittest.TestCase):
    def test_records_then_exports_into_one_folder(self):
        from profiler import capture as capture_module
        with tempfile.TemporaryDirectory() as base, \
                mock.patch.object(capture_module.sampler, "record", return_value=971) as rec, \
                mock.patch.object(capture_module.replay, "to_collapsed", return_value=971) as collapsed, \
                mock.patch.object(capture_module.replay, "to_flamegraph", return_value=971) as flame:
            result = capture_module.capture(4321, duration=5, interval_us=20_000, base=base)

            self.assertEqual(result.samples, 971)
            self.assertEqual(result.trace.name, "trace.bin")
            self.assertEqual(result.stacks.name, "stacks.txt")
            self.assertEqual(result.flamegraph.name, "flamegraph.html")
            self.assertTrue(result.folder.is_dir())
            # all three files live in the same new folder
            self.assertEqual({result.trace.parent, result.stacks.parent, result.flamegraph.parent},
                             {result.folder})
            rec.assert_called_once_with(4321, result.trace, duration=5, interval_us=20_000, mode="wall")
            collapsed.assert_called_once_with(result.trace, result.stacks)
            flame.assert_called_once_with(result.trace, result.flamegraph)

    def test_recording_failure_skips_export(self):
        from profiler import capture as capture_module
        with tempfile.TemporaryDirectory() as base, \
                mock.patch.object(capture_module.sampler, "record", side_effect=RuntimeError("no sudo")), \
                mock.patch.object(capture_module.replay, "to_collapsed") as collapsed:
            with self.assertRaises(RuntimeError):
                capture_module.capture(1, base=base)
            collapsed.assert_not_called()


class CaptureListingTests(unittest.TestCase):
    def test_new_capture_shows_up_in_list_captures(self):
        from profiler import capture as capture_module
        with tempfile.TemporaryDirectory() as base, \
                mock.patch.object(capture_module.sampler, "record", return_value=5), \
                mock.patch.object(capture_module.replay, "to_collapsed", return_value=5), \
                mock.patch.object(capture_module.replay, "to_flamegraph", return_value=5):
            self.assertEqual(storage.list_captures(base), [])
            result = capture_module.capture(1, base=base)
            self.assertEqual([Path(p) for p in storage.list_captures(base)], [result.folder])


if __name__ == "__main__":
    unittest.main()
