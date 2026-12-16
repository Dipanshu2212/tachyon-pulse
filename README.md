# TachyonPulse

TachyonPulse is Infotact Solutions' Project 2, a production profiler for Python services that combine `asyncio` and worker threads. It helps an operator investigate a live service by attaching to its process ID (PID), finding the thread and coroutine stacks involved in a slowdown, and viewing the results in a browser. An authorized operator can profile the running service without changing its code or restarting it.

This architecture baseline follows the Project 2 brief on pages 3–4 of `PROJECT.pdf`.

## Run the Week 1 demo

Use Linux, CPython 3.15, uv, and k6. In the first terminal, install the locked Python dependencies and start one local FastAPI worker. Uvicorn logs the server PID, and `GET /health` also returns it. [Install k6](https://grafana.com/docs/k6/latest/set-up/install-k6/)

```bash
uv sync --locked --python 3.15
uv run --locked uvicorn tachyon_pulse.simulator:app --host 127.0.0.1 --port 8000 --workers 1 --no-access-log
```

The simulator has a fast `/health` route, a synchronous 50 ms sleep inside `/block`, and an equivalent cooperative sleep in `/await`. A background thread runs a short CPU burst once per second. Set `PULSE_CPU_BURST_MS` when starting Uvicorn to change the burst from its 20 ms default, or set it to zero for an idle worker. Set `PULSE_MEMORY_MIB=8` at startup to retain 1 MiB each second until the worker reaches 8 MiB. Memory growth defaults to zero.

In a second terminal, warm up the service and record a baseline. The k6 scenario starts 40 requests per second for 60 seconds and sends one in 20 to `/block`. The other requests go to `/health`. k6 records per-request latency tagged by route and checks for failed requests and dropped iterations.

```bash
mkdir -p artifacts
PULSE_DURATION=10s k6 run load/steady.js
k6 run --out json=artifacts/baseline.jsonl load/steady.js
```

Repeat the warm-up for the attached run. Then use a third terminal to read the PID and start sampling. Tachyon reads the running process externally, subject to the host's process-read permissions. Each output line is a folded call stack followed by its sample count. [Tachyon attach and platform requirements](https://docs.python.org/3.15/library/profiling.sampling.html#the-attach-command)

```bash
PULSE_PID=$(curl -fsS http://127.0.0.1:8000/health | uv run --locked python -c 'import json, sys; print(json.load(sys.stdin)["pid"])')
uv run --locked tachyon-pulse attach "$PULSE_PID" --duration 75 --rate 250 --output artifacts/attached.folded
```

While the capture runs, start the same k6 workload in the second terminal. After both commands finish, confirm the service still responds and look for the planted stacks.

```bash
k6 run --out json=artifacts/attached.jsonl load/steady.js
curl -fsS http://127.0.0.1:8000/health
rg 'background_worker|blocking_dependency' artifacts/attached.folded
```

To run the cooperative control, use `PULSE_PROBE=/await k6 run --out json=artifacts/control.jsonl load/steady.js`. Compare `/health` latency across the blocker and control runs. Keep the request mix, worker settings, Python build, and host fixed when comparing the baseline and attached runs. Use a separate workload near service capacity for the mid-project throughput target.

Use `--format binary --output artifacts/samples.bin` for a capture you can replay later with `uv run --locked python -m profiling.sampling replay --collapsed artifacts/samples.bin`. [Tachyon record and replay](https://docs.python.org/3.15/library/profiling.sampling.html#record-and-replay-workflow)

## Architecture

| Component | Responsibility |
| --- | --- |
| External capture CLI | Wrap the CPython 3.15 Tachyon `attach` and `dump` commands. Capture OS-thread Python stacks and reconstruct `asyncio` await chains. Use the nonblocking capture mode and report permission, version, and target-exit errors clearly. |
| Session and sample adapter | Own the capture process and normalize data into versioned profiles. Preserve the available timestamps, thread and task context, frame locations, sampling settings, and capture diagnostics. Bound session duration, memory, and intermediate storage. |
| Event-loop blocker detector | Use repeated wall-clock observations on the event-loop thread to flag candidate blocking calls above a configurable threshold, initially 20 ms. Show the coroutine path, call site, sample evidence, and estimated duration. Use an opt-in `sys.monitoring` harness to measure reference spans in a separately configured simulator run. |
| Differential flamegraph compiler | Fold repeated stacks, then compare snapshots from the same workload and sampling mode. Use CPU-mode captures for CPU regressions and wall-clock captures for blocking diagnostics. Show each side's sample share and signed change. Use Python for the reference logic and Rust for the high-volume aggregation path. |
| Self-hosted dashboard | Render flamegraphs in React with D3. Load static profiles first, then refresh live views over WebSockets every two seconds. Display blocker alerts and thread dumps, support search, and export a standalone HTML report. |
| Health-check trigger | Observe a configured service health endpoint and take a bounded one-shot thread and coroutine dump on timeout. Save the tracebacks with timestamps and trigger context, and deduplicate consecutive timeout events. |

## Design decisions to validate

- **Initial runtime.** Use Linux and matching CPython 3.15 builds for the profiler and simulator. Verify on a controlled process that Tachyon can read all threads, show `asyncio` await chains, and capture a one-shot dump with the permissions available in the demo environment. [CPython Tachyon reference](https://docs.python.org/3.15/library/profiling.sampling.html)
- **Blocker evidence.** `sys.monitoring` registers execution callbacks inside the interpreter being observed. Use that evidence to validate the external detection heuristic in a separate run. For the unchanged-target demo, rely on external samples with temporal evidence and report durations as estimates. Verify early that the chosen capture format preserves enough context to distinguish the planted synchronous block from a cooperative await. Confirm whether this evidence meets the brief's exact-attribution requirement. [CPython execution monitoring reference](https://docs.python.org/3.15/library/sys.monitoring.html)
- **Live capture.** Validate the capture-to-dashboard path before committing to a streaming format. Tachyon supports binary record and replay and can emit folded stacks. Check whether bounded capture windows can deliver browser updates every two seconds with acceptable gaps and overhead. [CPython record and replay workflow](https://docs.python.org/3.15/library/profiling.sampling.html#record-and-replay-workflow)

## Implementation milestones

| Milestone | Deliverable |
| --- | --- |
| Week 1 | Build the PID attach CLI and a reproducible FastAPI simulator with an `asyncio` event loop, background threads, and controllable CPU spikes, memory growth, and synchronous loop blockers. Capture stacks from the already-running simulator. |
| Week 2 | Validate nested await chains and per-thread views. Render a static folded profile in the React and D3 dashboard. Test the external blocker detector on the simulator. |
| Mid-project review | Show **under 2% FastAPI throughput degradation** with the profiler attached. Demonstrate that external capture pinpoints a hidden **50 ms `time.sleep()`** inside an async route on the unchanged running target. |
| Week 3 | Compare before-and-after CPU profiles and highlight a planted regression. Stream live profiles over WebSockets with two-second dashboard updates. |
| Week 4 | Trigger a one-shot thread and coroutine dump on a health-check timeout. Finish search, blocker alerts, standalone HTML export, and the reproducible demo. |

## Acceptance evidence

- Repeat the benchmark with and without TachyonPulse, using the same warmed-up FastAPI workload, request mix, and client concurrency at a load that exposes throughput limits. Record requests per second, p99 latency, capture settings, and environment details. Calculate throughput loss as `1 - attached throughput / baseline throughput` and verify the brief's under-2% target.
- The blocker demo identifies the planted source location and coroutine path using external samples. Check the same detector against a matching route using `await asyncio.sleep()` as a control.
- Comparable CPU snapshots localize a known regression. The dashboard shows live updates and lets the operator inspect or export the captured profiles. A simulated timeout produces one saved dump for the incident.

GitHub setup and external integrations follow the local architecture phase.
