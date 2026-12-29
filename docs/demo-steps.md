# Demo steps (about 3 minutes)

Goal: find a hidden 50 ms `time.sleep()` that blocks the event loop of a running
server, without changing the server code. Tested on macOS with Python 3.15.
macOS needs `sudo` to attach to another process, so run `sudo -v` once first.

## 1. Start the target app (terminal 1)

```bash
cd ~/tachyon-pulse
.venv/bin/python target_app.py --mode block
```

`--mode block` makes every `/work` request call `time.sleep(0.05)` inside an
`async def`, which freezes the whole event loop.

## 2. Send traffic (terminal 2)

```bash
for i in $(seq 300); do curl -s http://127.0.0.1:8000/work > /dev/null; done
```

Start this right before step 3 so the server is busy while we record.

## 3. Attach by PID and record (terminal 2)

```bash
PID=$(lsof -ti:8000 | head -1)
sudo .venv/bin/python tachyonpulse.py dump $PID
sudo .venv/bin/python tachyonpulse.py attach $PID -d 10 -o captures/demo.bin
```

- `dump` prints the current stack of every thread (quick look).
- `attach` records 10 seconds at 100 Hz and prints how many samples were saved.

## 4. Turn the recording into a flamegraph

```bash
.venv/bin/python -c "from profiler.replay import to_flamegraph; to_flamegraph('captures/demo.bin', 'captures/demo.html')"
open captures/demo.html
```

Hover the widest bar: it should be the workload function with the `time.sleep`
line and a large share of the samples.

## 5. Optional: async-aware view

```bash
sudo .venv/bin/python -c "from profiler.sampler import record_async; print(record_async($PID, 'captures/demo-async.txt', 5, 10000, include_waiting=True))"
```

This shows asyncio tasks and where they wait. A route blocked by `time.sleep`
does not show here, so the wall-clock recording from step 3 is the one that
finds blockers.

## 6. Overhead check

```bash
sudo .venv/bin/python scripts/overhead.py --pid $PID --url http://127.0.0.1:8000/health --rounds 3 --seconds 10
```

Do not send `/work` traffic during this step, so `/health` is not slowed down by
the blocking workload. Result: see the README.

## What to say

1. The profiler attaches to a live process by PID and never touches its code.
2. Wall-clock mode is needed to see sleeping/blocking calls.
3. The flamegraph points to the exact line that blocks the event loop.
4. Real bug I found: Tachyon said 1000 samples but the file held 971, so the
   tool now reports the number of samples actually saved.
5. Tachyon does not allow `--async-aware` together with `--binary`, so async
   recording writes text/HTML directly.
