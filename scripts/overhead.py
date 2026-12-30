"""Measure how much TachyonPulse slows down a running web server.

The script sends load to a URL, first without the profiler and then while the
profiler is attached to the server PID, and compares requests per second.
It alternates the two modes for several rounds to reduce noise.

Example (macOS needs sudo to attach to another process):

    sudo .venv/bin/python scripts/overhead.py --pid 12345 \
        --url http://127.0.0.1:8000/health --rounds 3 --seconds 10
"""

import argparse
import statistics
import sys
import threading
import time
import http.client
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from profiler.sampler import record  # noqa: E402


def measure(url, seconds, workers):
    """Return requests per second achieved against url for the given time."""
    parts = urllib.parse.urlsplit(url)
    path = parts.path or "/"
    deadline = time.perf_counter() + seconds
    counts = [0] * workers

    def worker(index):
        # One keep-alive connection per worker, so we measure the server and
        # not the cost of opening thousands of sockets.
        connection = http.client.HTTPConnection(parts.hostname, parts.port, timeout=5)
        while time.perf_counter() < deadline:
            try:
                connection.request("GET", path)
                connection.getresponse().read()
                counts[index] += 1
            except (OSError, http.client.HTTPException):
                connection.close()
                connection = http.client.HTTPConnection(parts.hostname, parts.port, timeout=5)
        connection.close()

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(workers)]
    started = time.perf_counter()
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return sum(counts) / (time.perf_counter() - started)


def measure_profiled(url, seconds, workers, pid, interval_us, output):
    """Run the load while record() samples the server in the background."""
    error = []

    def run_profiler():
        try:
            record(pid, output, duration=seconds, interval_us=interval_us)
        except Exception as exc:  # report after the load finishes
            error.append(exc)

    profiler = threading.Thread(target=run_profiler)
    profiler.start()
    time.sleep(1)  # let the profiler attach before counting requests
    rps = measure(url, seconds - 1, workers)
    profiler.join()
    if error:
        raise error[0]
    return rps


def main():
    parser = argparse.ArgumentParser(description="TachyonPulse overhead audit")
    parser.add_argument("--pid", type=int, help="server PID (omit for baseline only)")
    parser.add_argument("--url", default="http://127.0.0.1:8000/health")
    parser.add_argument("--seconds", type=int, default=10, help="length of each run")
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--workers", type=int, default=8, help="parallel clients")
    parser.add_argument("--interval-us", type=int, default=10000, help="sampling interval (10000 = 100 Hz)")
    parser.add_argument("--output", default="captures/overhead.bin")
    args = parser.parse_args()

    measure(args.url, 2, args.workers)  # warm-up
    baseline, profiled = [], []
    for number in range(1, args.rounds + 1):
        rps = measure(args.url, args.seconds, args.workers)
        baseline.append(rps)
        print(f"round {number}: baseline  {rps:8.1f} req/s")
        if args.pid:
            rps = measure_profiled(args.url, args.seconds, args.workers,
                                   args.pid, args.interval_us, args.output)
            profiled.append(rps)
            print(f"round {number}: profiled  {rps:8.1f} req/s")

    base = statistics.median(baseline)
    print(f"\nbaseline median: {base:.1f} req/s")
    if profiled:
        prof = statistics.median(profiled)
        drop = (base - prof) / base * 100
        print(f"profiled median: {prof:.1f} req/s")
        print(f"throughput change: {drop:.2f}% lower with the profiler attached")
        print("PASS (< 2%)" if drop < 2 else "FAIL (>= 2%)")


if __name__ == "__main__":
    main()
