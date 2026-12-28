"""Capture stacks from an already-running CPython process."""

import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def positive_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("expected a positive integer") from None
    if number <= 0:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return number


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)
    attach = subcommands.add_parser("attach", help="sample a running CPython 3.15 process")
    attach.add_argument("pid", type=positive_int, help="PID of the running Python process")
    attach.add_argument(
        "--duration", type=positive_int, default=10, metavar="SECONDS",
        help="capture duration in seconds (default: 10)",
    )
    attach.add_argument(
        "--rate", type=positive_int, default=250, metavar="HZ",
        help="requested samples per second (default: 250)",
    )
    attach.add_argument(
        "--format", choices=("folded", "binary"), default="folded",
        help="folded stack counts or a binary capture for replay (default: folded)",
    )
    attach.add_argument("--output", type=Path, required=True, metavar="FILE", help="capture path")
    attach.add_argument(
        "--async-aware", action="store_true", help="reconstruct coroutine await chains"
    )
    attach.add_argument(
        "--async-mode", choices=("running", "all"), default="running",
        help="include running tasks or all tasks in async-aware captures",
    )
    args = parser.parse_args()
    if args.async_mode != "running" and not args.async_aware:
        parser.error("--async-mode all requires --async-aware")

    output = args.output.absolute()
    format_flag = {"folded": "--collapsed", "binary": "--binary"}[args.format]
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix=".tachyon-pulse-", dir=output.parent) as temporary:
            capture = Path(temporary) / "capture"
            result = subprocess.run(
                [
                    sys.executable,
                    "-m", "profiling.sampling",
                    "attach", str(args.pid),
                    "--all-threads",
                    "--duration", str(args.duration),
                    "--sampling-rate", str(args.rate),
                    *(["--async-aware", "--async-mode", args.async_mode] if args.async_aware else []),
                    format_flag,
                    "--output", str(capture),
                ],
                stdout=subprocess.PIPE,
                text=True,
            )
            if result.returncode:
                if result.stdout:
                    print(result.stdout, end="", file=sys.stderr)
                return result.returncode if result.returncode > 0 else 128 - result.returncode
            if not capture.is_file() or capture.stat().st_size == 0:
                print(f"Tachyon returned no stack samples for PID {args.pid}.", file=sys.stderr)
                return 1
            capture.replace(output)
    except KeyboardInterrupt:
        return 130
    except OSError as error:
        print(f"Could not capture PID {args.pid}: {error}", file=sys.stderr)
        return 1

    print(f"Saved stack samples for PID {args.pid} to {output}")
    return 0
