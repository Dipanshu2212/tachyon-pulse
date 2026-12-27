"""Member 1 – command line interface for the two profiling operations."""
import argparse
import math
from pathlib import Path
import sys

from .process_manager import check_target
from .sampler import dump, record
from .differential import compare, read_cpu_counts


def positive_int(text: str) -> int:
    value = int(text)
    if value <= 0:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return value


def positive_float(text: str) -> float:
    value = float(text)
    if not math.isfinite(value) or value <= 0:
        raise argparse.ArgumentTypeError("expected a finite value above zero")
    return value


def arguments(argv=None):
    parser = argparse.ArgumentParser(description="TachyonPulse | CPython 3.15 sampling profiler")
    commands = parser.add_subparsers(dest="command", required=True)
    snapshot = commands.add_parser("dump", help="print one raw stack per Python thread")
    attach = commands.add_parser("attach", help="save timestamped stacks to a Tachyon binary")
    for command in (snapshot, attach):
        command.add_argument("pid", type=positive_int, help="running CPython 3.15 PID")
        command.add_argument("--main-thread", action="store_true", help="only inspect the main thread")
    attach.add_argument("-d", "--duration", type=positive_float, default=10.0,
                        metavar="SECONDS", help="recording length (default 10 seconds)")
    timing = attach.add_mutually_exclusive_group()
    timing.add_argument("-r", "--rate", type=positive_int, default=100, metavar="HZ",
                        help="requested samples per second (default 100)")
    timing.add_argument("--interval-ms", type=positive_float, help="milliseconds between samples")
    attach.add_argument("-o", "--output", required=True, type=Path, help="output binary path")
    attach.add_argument("--mode", choices=("wall", "cpu"), default="wall", help="sampling mode")
    differential = commands.add_parser("compare", help="compare two folded CPU profiles")
    differential.add_argument("before", type=Path)
    differential.add_argument("after", type=Path)
    differential.add_argument("--limit", type=positive_int, default=20)
    args = parser.parse_args(argv)
    if args.command == "attach":
        if args.interval_ms is None:
            if args.rate > 1_000_000:
                parser.error("maximum sampling rate is 1000000 Hz")
            args.interval_us = round(1_000_000 / args.rate)
        else:
            if not 0.001 <= args.interval_ms <= 1000:
                parser.error("interval must be between 0.001 and 1000 milliseconds")
            args.interval_us = round(args.interval_ms * 1000)
    return args


def main(argv=None) -> int:
    args = arguments(argv)
    if args.command == "compare":
        try:
            changes = compare(read_cpu_counts(args.before), read_cpu_counts(args.after))
        except (OSError, ValueError) as exc:
            print(f"Could not compare profiles: {exc}", file=sys.stderr)
            return 1
        print(" Before %   After %   Change pp  Frame")
        for change in changes[:args.limit]:
            print(f"{change.before:9.2f} {change.after:9.2f} {change.delta:+11.2f}  {change.frame}")
        return 0
    try:
        target = check_target(args.pid)
        if args.command == "dump":
            dump(target.pid, all_threads=not args.main_thread)
        else:
            count = record(target.pid, args.output, duration=args.duration,
                           interval_us=args.interval_us, all_threads=not args.main_thread,
                           mode=args.mode)
            if not target.is_running():
                print("Target exited during recording. Keeping captured samples.", file=sys.stderr)
            print(f"Saved {count} samples to {args.output}", file=sys.stderr)
    except KeyboardInterrupt:
        return 130
    except PermissionError as exc:
        print(f"Permission denied for PID {args.pid} or output path. {exc}", file=sys.stderr)
        print("Check the output folder and OS permission to inspect this process.", file=sys.stderr)
        return 1
    except (ImportError, OSError, OverflowError, RuntimeError, ValueError, SystemExit) as exc:
        print(f"TachyonPulse (PID {args.pid}) – {exc}", file=sys.stderr)
        return 1
    return 0
