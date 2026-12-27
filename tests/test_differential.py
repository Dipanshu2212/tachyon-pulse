import contextlib
import io
from pathlib import Path
import tempfile
import unittest

from profiler.cli import main
from profiler.differential import compare, read_cpu_counts


class DifferentialTests(unittest.TestCase):
    def test_normalizes_different_sample_totals(self):
        with tempfile.TemporaryDirectory() as directory:
            before = Path(directory) / "before.txt"
            after = Path(directory) / "after.txt"
            before.write_text("root;work 30\nroot;idle 70\n", encoding="utf-8")
            after.write_text("root;work 120\nroot;idle 80\n", encoding="utf-8")
            changes = compare(read_cpu_counts(before), read_cpu_counts(after))
            by_frame = {change.frame: change for change in changes}
            self.assertAlmostEqual(by_frame["work"].delta, 30)
            self.assertAlmostEqual(by_frame["idle"].delta, -30)
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(main(["compare", str(before), str(after)]), 0)
            self.assertIn("work", output.getvalue())

    def test_added_removed_and_recursive_frames(self):
        with tempfile.TemporaryDirectory() as directory:
            before = Path(directory) / "before.txt"
            after = Path(directory) / "after.txt"
            before.write_text("root;recur;recur 2\n", encoding="utf-8")
            after.write_text("root;new 4\n", encoding="utf-8")
            changes = {change.frame: change.delta for change in
                       compare(read_cpu_counts(before), read_cpu_counts(after))}
            self.assertEqual(changes, {"new": 100, "recur": -100})

    def test_invalid_and_empty_profiles(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "profile.txt"
            for content in ("", "broken", "root; 4", "root 0"):
                path.write_text(content, encoding="utf-8")
                with self.assertRaises(ValueError):
                    read_cpu_counts(path)


if __name__ == "__main__":
    unittest.main()
