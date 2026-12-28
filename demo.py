"""One-command local demo. The profiler is the target's parent process."""
import argparse
from contextlib import contextmanager
from datetime import datetime
import json
from pathlib import Path
import socket
import subprocess
import sys
from threading import Event, Thread
import time
from urllib.request import Request, urlopen
from profiler.cli import main as profile
import psutil

ROOT = Path(__file__).resolve().parent


def request(port: int, path: str, method: str = "GET", data=None) -> dict:
    url = f"http://127.0.0.1:{port}/{path}"
    body = json.dumps(data).encode() if data is not None else None
    headers = {"Content-Type": "application/json"} if body is not None else {}
    with urlopen(Request(url, data=body, headers=headers, method=method), timeout=5) as response:
        return json.load(response)


@contextmanager
def mixed_workload(port: int):
    request(port, "mode", "POST", {"mode": "mixed"})
    stop = Event()
    results = {"completed": 0, "error": None}

    def run_requests():
        try:
            while not stop.is_set():
                request(port, "work")
                results["completed"] += 1
        except OSError as exc:
            results["error"] = str(exc)

    worker = Thread(target=run_requests)
    worker.start()
    try:
        yield results
    finally:
        stop.set()
        worker.join()
        request(port, "mode", "POST", {"mode": "idle"})


@contextmanager
def local_target():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    command = [sys.executable, str(ROOT / "target_app.py"), "--mode", "idle", "--port", str(port)]
    process = subprocess.Popen(command, stdout=subprocess.DEVNULL)
    try:
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError("Target exited during startup. Check installed dependencies.")
            try:
                health = request(port, "health")
            except OSError:
                time.sleep(0.1)
                continue
            target_pid = health.get("pid")
            children = psutil.Process(process.pid).children(recursive=True)

            if target_pid not in [process.pid, *(p.pid for p in children)]:
                raise RuntimeError("Unexpected target process.")
            break
        else:
            raise TimeoutError("Local target did not start within 20 seconds.")
        yield target_pid, port
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def export(recording: Path, option: str, destination: Path):
    subprocess.run([sys.executable, "-m", "profiling.sampling", "replay",
                    option, "-o", str(destination), str(recording)], check=True)
    if not destination.is_file() or not destination.stat().st_size:
        raise RuntimeError(f"Tachyon produced no {destination.name}.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--simulator-only", action="store_true",
                        help="run the workload and display metrics without inspecting a PID")
    args = parser.parse_args()
    with local_target() as (pid, port):
        print(f"Started local target PID {pid}", flush=True)
        with mixed_workload(port) as metrics:
            if args.simulator_only:
                time.sleep(7)
            else:
                if profile(["dump", str(pid)]):
                    return 1
                folder = ROOT / "captures" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
                trace = folder / "trace.bin"
                if profile(["attach", str(pid), "-d", "8", "-r", "100", "-o", str(trace)]):
                    return 1
        print(json.dumps(metrics, indent=2))
        if metrics["error"]:
            return 1
    if not args.simulator_only:
        export(trace, "--collapsed", folder / "stacks.txt")
        export(trace, "--flamegraph", folder / "flamegraph.html")
        print(f"Open {folder / 'flamegraph.html'} in a browser.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"Demo failed – {exc}", file=sys.stderr)
        raise SystemExit(1)
