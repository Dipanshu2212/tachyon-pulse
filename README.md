# TachyonPulse · Week 1

Use a local FastAPI server to reproduce a slow event loop, CPU spikes and growing memory use. Capture Python stacks from a separate process using CPython 3.15's built-in Tachyon profiler.

## Windows quick start

Extract the ZIP and open PowerShell in the directory containing this README. Install a standard 64-bit CPython 3.15 build first. The commands below call the virtual environment directly, so PowerShell script activation is optional.

```powershell
py -3.15 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe demo.py
```

The demo starts a local target on a free port, prints one stack dump, records eight seconds of mixed workloads, prints metrics and shuts down its own target. On successful replay, open `captures/<date-time>/flamegraph.html` in your browser. The same folder contains `trace.bin` (timestamped samples) and `stacks.txt` (stack counts).

If the OS denies PID inspection, test the simulator independently.

```powershell
.\.venv\Scripts\python.exe demo.py --simulator-only
```

On Linux or macOS, use `python3.15 -m venv .venv` and replace the Windows Python path with `.venv/bin/python`.

## Run the two groups separately

**Terminal 1** — start a single server with the workload paused.

```powershell
.\.venv\Scripts\python.exe target_app.py --mode idle
```

Visit [the local API controls](http://127.0.0.1:8000/docs) or run the commands below. Keep this terminal open. Avoid reload mode and multiple workers because they change the target PID.

**Terminal 2** — in the same project folder, run a baseline request, start mixed mode and record the server. PowerShell reserves `$PID`, so use `$targetPid`.

```powershell
$python = ".\.venv\Scripts\python.exe"
$base = "http://127.0.0.1:8000"
$targetPid = (Invoke-RestMethod "$base/health").pid
Invoke-RestMethod "$base/normal?tasks=5&delay_ms=100"
Invoke-RestMethod -Method Post "$base/start?mode=mixed"
& $python tachyonpulse.py dump $targetPid
& $python tachyonpulse.py attach $targetPid -d 10 -r 100 -o captures/mixed.bin
Invoke-RestMethod "$base/status" | ConvertTo-Json
Invoke-RestMethod -Method Post "$base/reset"
```

After a successful recording, replay it as text or an interactive HTML flame graph.

```powershell
& $python -m profiling.sampling replay --collapsed -o captures/stacks.txt captures/mixed.bin
& $python -m profiling.sampling replay --flamegraph -o captures/flamegraph.html captures/mixed.bin
Start-Process .\captures\flamegraph.html
```

Use Ctrl+C in Terminal 1 to exit. To profile another compatible process you control, pass its numeric PID to `dump` or `attach`. Neither command starts or terminates that process.

## What each member owns

| Member | Files | Verification |
| --- | --- | --- |
| 1 · PID and CLI | `tachyonpulse.py`, `profiler/cli.py`, `profiler/process_manager.py` | Check help, invalid inputs, missing PIDs and access errors. |
| 2 · Stack capture | `profiler/sampler.py`, `profiler/storage.py` | Dump threads, record a binary and inspect replayed stacks. |
| 3 · API and asyncio | `target_app.py`, `simulator/target_app.py`, `simulator/async_workloads.py` | Compare a normal request with a blocked loop. |
| 4 · Workloads | `simulator/cpu_workloads.py`, `simulator/memory_workloads.py`, `simulator/workload_manager.py` | Check worker CPU, memory cap, stop and reset. |

Both groups share `demo.py` and integration testing. The Week 1 deliverables use the built-in replay viewer. A custom React dashboard and WebSocket streaming are outside this week's scope.

## Profiler controls

- `dump PID` prints raw Python tracebacks with thread IDs, files, functions and line numbers.
- `attach PID -o FILE` records wall-clock samples for 10 seconds at a requested 100 Hz by default. Set `-d` in seconds and choose either `-r 200` or `--interval-ms 5` for a 5 ms interval. The achieved rate varies.
- Both commands capture all Python threads by default. Add `--main-thread` to isolate the event loop. The CPU workload runs on a worker, so keep all threads enabled when looking for CPU spikes.
- Output directories are created as needed. A completed capture replaces any existing file at the chosen output path. A failed capture leaves the previous file intact. If the target exits early, a shorter valid recording may be saved.
- Sampling uses the external `profiling.sampling` API. No target code changes or in-process monitoring hooks are needed. The API imports are isolated in `profiler/sampler.py` for version maintenance.

## Workload controls

| Route | Purpose |
| --- | --- |
| GET /health | Return the actual server PID and readiness. |
| GET /normal?tasks=5&delay_ms=100 | Run concurrent async timers and report elapsed server time. |
| GET /status | Inspect process CPU, RSS, retained payload, timer lag and completed event counts. |
| POST /start?mode=mixed | Switch modes without clearing previous measurements. |
| POST /stop | Finish the current event and keep retained buffers. |
| POST /reset | Stop work, release buffers and clear counters and timer lag. |

Use `idle`, `cpu`, `leak`, `block`, `json` or `mixed`. Mixed mode shuffles each complete round. Tune the duration of each CPU, sleep or JSON event with `duration_ms` (10–1500), the pause before each event with `pause_ms` (50–5000), and the retained amount per leak with `leak_mib` (1–8).

```powershell
Invoke-RestMethod -Method Post "$base/start?mode=block&duration_ms=500&pause_ms=250"
Start-Sleep -Seconds 3
Invoke-RestMethod "$base/status"
```

### How to read the results

- **CPU** — look for `cpu_spike` on a worker thread. CPU percentage covers the period since the previous metrics read. Very frequent reads can be noisy.
- **Block** — `block_event_loop` deliberately calls synchronous sleep. The 50 ms timer wakes late, so peak lag rises even when CPU use stays low.
- **JSON** — `decode_order_batch` repeatedly parses JSON on the event loop. Both CPU usage and timer lag can rise.
- **Leak** — check `retained_mib` and `rss_mib`. Retained payload is capped at 96 MiB. Total process memory includes the interpreter and other allocations. RSS may remain elevated after reset. A brief allocation can fall between stack samples. This profiler records stacks, so use the simulator metrics to track retained bytes.

Keep the simulator on localhost. It intentionally stalls requests and consumes resources. Only profile processes you are authorized to inspect. Stack dumps can expose source paths and source lines.

## Tests and troubleshooting

```powershell
.\.venv\Scripts\python.exe -m unittest discover -v
```

The suite starts a real local Uvicorn server, exercises all four faults, validates input bounds, checks output preservation, and uses controlled frames with the real Tachyon binary writer and replay tools. A separate live test attaches to a sleeping child process and checks for `wait_for_profile`. A skipped live test means OS access still needs verification on the intended machine.

- **Access denied** — verify the capture folder is writable and that your account has permission to inspect the target. Windows can require administrative privileges or the debug privilege. Some Linux systems restrict inspection to parent processes, so try the single-command demo. Avoid weakening system-wide protections.
- **Incompatible target** — use the same CPython 3.15 installation for both processes, including the same threading build. The Python 3.15 standard library supplies Tachyon. Do not install an unrelated package with a similar name.
- **Port already used** — start the server with `--port 8001` and update `$base` accordingly.
- **Missing samples** — confirm the PID with `/health`, start the workload and increase the recording duration.

Reference — [CPython 3.15 statistical profiler documentation](https://docs.python.org/3.15/library/profiling.sampling.html).

## Architecture and design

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

## Week 2 dashboard

From the repository root, install the dashboard dependencies and start Vite.

```bash
npm ci --prefix dashboard
npm run dev --prefix dashboard
```

Open the URL printed by Vite. The explorer starts with an illustrative profile. Use **Open folded profile** to load a capture, search for a frame, and select frames to zoom. **Reset zoom** returns to the full graph.

To request coroutine-aware samples from the running simulator, use the existing PID and choose whether to include waiting tasks.

```bash
uv run tachyon-pulse attach "$PULSE_PID" --async-aware --async-mode all --duration 10 --output artifacts/async.folded
```

The default async mode is `running`. Async-aware captures and CPU-mode sampling are separate options in CPython. Folded files aggregate counts and do not retain a timeline or separate thread IDs. Use the profiler's structured output when validating thread and task attribution.

## Week 3: Compare CPU profiles

Capture two runs of the same workload using the same Python build, sampling
rate and duration. Use `--mode cpu` for both captures. Replace the PID
variables with the running simulator PID for each run.

```bash
python tachyonpulse.py attach "$BEFORE_PID" --mode cpu -d 10 -r 100 -o captures/before.bin
python tachyonpulse.py attach "$AFTER_PID" --mode cpu -d 10 -r 100 -o captures/after.bin
python -m profiling.sampling replay --collapsed -o captures/before.txt captures/before.bin
python -m profiling.sampling replay --collapsed -o captures/after.txt captures/after.bin
python tachyonpulse.py compare captures/before.txt captures/after.txt --limit 20
```

The comparison ranks exclusive leaf-frame sample shares by absolute change in
percentage points. A positive value means a frame accounts for a larger share
of the second profile. This is a relative measure and does not establish an
absolute CPU-time regression. Folded files do not identify their sampling
mode, so supply CPU profiles from comparable runs.
