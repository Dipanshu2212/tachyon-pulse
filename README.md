# TachyonPulse

Use a local FastAPI server to reproduce a slow event loop, CPU spikes and growing memory use. Capture Python stacks from a separate process using CPython 3.15's built-in Tachyon profiler.

For dashboard setup, capture interpretation and CPU comparison, see the [Profile explorer guide](docs/profile-explorer.md).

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

## Run the simulator separately

Start the local server in PowerShell.

```powershell
.\.venv\Scripts\python.exe target_app.py --mode idle
```

Open [the API controls](http://127.0.0.1:8000/docs). The server executes the
selected workload when a request reaches `/work`.

In another PowerShell terminal, select a mode and make a request.

```powershell
$base = "http://127.0.0.1:8000"
Invoke-RestMethod -Method Post "$base/mode" -ContentType "application/json" -Body '{"mode":"mixed"}'
Invoke-RestMethod "$base/work"
Invoke-RestMethod "$base/health"
```

See the [profile explorer guide](docs/profile-explorer.md) for recording
workload requests and loading the resulting folded file in the dashboard.
Use Ctrl+C to stop the server.

## What each member owns

| Member | Files | Verification |
| --- | --- | --- |
| 1 · PID and CLI | `tachyonpulse.py`, `profiler/cli.py`, `profiler/process_manager.py` | Check help, invalid inputs, missing PIDs and access errors. |
| 2 · Stack capture | `profiler/sampler.py`, `profiler/storage.py` | Dump threads, record a binary and inspect replayed stacks. |
| 3 · API and asyncio | `target_app.py`, `simulator/target_app.py`, `simulator/async_workloads.py` | Compare a normal request with a blocked loop. |
| 4 · Workloads | `simulator/cpu_workloads.py`, `simulator/memory_workloads.py`, `simulator/workload_manager.py` | Check CPU work, memory cap and workload modes. |

## Profiler controls

- `dump PID` prints raw Python tracebacks with thread IDs, files, functions and line numbers.
- `attach PID -o FILE` records wall-clock samples for 10 seconds at a requested 100 Hz by default. Set `-d` in seconds and choose either `-r 200` or `--interval-ms 5` for a 5 ms interval. The achieved rate varies.
- Both commands capture all Python threads by default. Add `--main-thread` to isolate the event loop. Keep all threads enabled when inspecting worker activity.
- Output directories are created as needed. Choose a new output path for each recording to preserve earlier captures.
- Sampling uses the external `profiling.sampling` API. No target code changes or in-process monitoring hooks are needed. The API imports are isolated in `profiler/sampler.py` for version maintenance.

## Workload controls

| Route | Purpose |
| --- | --- |
| GET /health | Return the server PID and readiness. |
| GET /mode | Return the selected workload mode. |
| POST /mode | Set the mode using a JSON body such as `{"mode":"cpu"}`. |
| GET /work | Execute the selected workload and report elapsed time. |
| GET /async/io | Run an asynchronous I/O delay. |
| GET /async/sleep | Run an asynchronous one-second sleep. |
| GET /async/concurrent | Run concurrent asynchronous I/O tasks. |

Available modes are `idle`, `cpu`, `leak`, `block`, `json` and `mixed`.
The memory workload retains up to 96 MiB. The blocking workload sleeps
synchronously for 50 ms. Keep the simulator on localhost.

## Tests and troubleshooting

```powershell
.\.venv\Scripts\python.exe -m unittest discover -v
```

The Python suite covers profiler command construction, storage, replay,
workloads and differential comparisons. Run `npm test --prefix dashboard`
for the folded-profile tests.

- **Access denied** — verify the capture folder is writable and that your account has permission to inspect the target. Windows can require administrative privileges or the debug privilege. Some Linux systems restrict inspection to parent processes, so try the single-command demo. Avoid weakening system-wide protections.
- **Incompatible target** — use the same CPython 3.15 installation for both processes, including the same threading build. The Python 3.15 standard library supplies Tachyon. Do not install an unrelated package with a similar name.
- **Port already used** — start the server with `--port 8001` and update `$base` accordingly.
- **Missing samples** — confirm the PID with `/health`, start the workload and increase the recording duration.

Reference — [CPython 3.15 statistical profiler documentation](https://docs.python.org/3.15/library/profiling.sampling.html).
 

## Member 2: stack collection, storage and replay

Files: `profiler/sampler.py`, `profiler/storage.py`, `profiler/replay.py`, `tests/`.

macOS needs `sudo` to attach to another process, and `--mode wall` is needed to see blocking calls such as `time.sleep()`. More notes are in `docs/macos-notes.md`.

### Record a running process

```bash
sudo .venv/bin/python tachyonpulse.py dump PID
sudo .venv/bin/python tachyonpulse.py attach PID -o captures/run.bin
```

`dump` prints the current stack of every thread. `attach` records samples and prints the number of samples actually saved (this can be a little lower than the number Tachyon says it captured, because failed samples are dropped).

### Turn a recording into something readable

```bash
.venv/bin/python -c "from profiler.replay import to_flamegraph; to_flamegraph('captures/run.bin', 'captures/run.html')"
.venv/bin/python -c "from profiler.replay import to_collapsed; to_collapsed('captures/run.bin', 'captures/run.txt')"
```

Open the `.html` file in a browser to see the flamegraph.

### Record and export in one step

`capture()` in `profiler/capture.py` joins recording, storage and replay:

```bash
sudo .venv/bin/python -c "from profiler.capture import capture; print(capture(PID, duration=10))"
```

It creates `captures/<date-time>/` and writes `trace.bin`, `stacks.txt` and
`flamegraph.html` there, then returns the paths and the number of samples that
were actually saved. If the recording fails (for example no `sudo`), nothing is
exported. Tested on a live `target_app.py`: 5 s, 486 samples, all three files created.
`storage.list_captures()` lists the folders made so far.

### Async-aware recording

`record_async()` in `profiler/sampler.py` uses Tachyon's `--async-aware` mode to show asyncio tasks. Tachyon does not allow this mode together with `--binary` or `--all-threads`, so the result is written directly as collapsed text or HTML. A route blocked by `time.sleep()` does not show up in this view, so use the normal wall-clock recording to find blockers.

### Run the tests

```bash
.venv/bin/python -m unittest discover -v
```

The 18 tests mock Tachyon, so they do not need `sudo`.


## Architecture and design

The table below describes the project design. Live streaming, blocker detection,
and health-check triggers are planned capabilities.

### Architecture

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

## Profile explorer and Week 3 comparison

The React dashboard opens folded stack profiles for inspection. It supports
sample-weighted sorting, hover details, total and self shares, search summaries,
zoom and call-path breadcrumbs. The CLI compares CPU sample shares between
two recordings.

See the [Profile explorer and CPU comparison guide](docs/profile-explorer.md)
for setup, the profiling demo, capture and replay commands, interpretation,
comparison and verification.

```bash
npm ci --prefix dashboard
npm run dev --prefix dashboard
```

## Overhead audit

Goal: the profiler should not slow the target down by more than 2%.

Method (`scripts/overhead.py`): 8 keep-alive clients send requests to `/health` of
`target_app.py`. Each round measures requests per second for 10 seconds without
the profiler, then 10 seconds while `record()` is attached to the server PID at
100 Hz in wall-clock mode. 3 rounds, median compared. Tested on a MacBook Air
(macOS, Python 3.15).

| | Round 1 | Round 2 | Round 3 | Median |
|---|---|---|---|---|
| Without profiler (req/s) | 6769 | 6789 | 6536 | 6769 |
| With profiler (req/s) | 6465 | 6743 | 6791 | 6743 |

Result: 0.38% lower throughput with the profiler attached, which is below the 2% limit (PASS).

Limits of this measurement:
- Round-to-round variation (about 4%) is larger than the measured difference, so the real overhead is "well under 2%", not exactly 0.38%.
- Under this load Tachyon reported an error rate of 66-71%, so only about 290-335 of the 1000 attempted samples were saved per run. The sampling attempts still ran at 100 Hz, which is what the overhead measures.
- Only the `/health` route was tested, not the CPU or blocking workloads.

Run it yourself:

```bash
sudo .venv/bin/python scripts/overhead.py --pid $(lsof -ti:8000 | head -1) --url http://127.0.0.1:8000/health --rounds 3 --seconds 10
```
