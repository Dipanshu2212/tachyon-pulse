"""Launch a single local FastAPI target. Keep one PID for the profiler."""
import argparse
from typing import get_args

import uvicorn

from simulator.target_app import app
from simulator.workload_manager import Mode


def main():
    parser = argparse.ArgumentParser(description="Run the local TachyonPulse simulator")
    parser.add_argument("--mode", choices=get_args(Mode), default="mixed")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("port must be between 1 and 65535")
    app.state.initial_mode = args.mode
    uvicorn.run(app, host="127.0.0.1", port=args.port, loop="asyncio")


if __name__ == "__main__":
    main()
