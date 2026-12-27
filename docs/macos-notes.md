# macOS notes (tested live on a MacBook Air, Apple Silicon)

These notes come from running Python 3.15's Tachyon profiler on a Mac with a small
test app of my own. They have not yet been verified against this repo's own code.

## Python 3.15 setup

macOS does not ship Python 3.15, and Tachyon (`profiling.sampling`) only exists in 3.15.

    brew install uv
    uv python install 3.15      # installed 3.15.2

## Tachyon commands

    python -m profiling.sampling {run,attach,dump,replay}

## Findings

- Attaching to another process on macOS needs `sudo`. Without it Tachyon prints
  "Permission Error: Unable to access process memory on macOS".
- Use `--mode wall`. A blocking `time.sleep()` uses no CPU, so CPU-based sampling misses it.
- Run `sudo -v` first so the password prompt does not interrupt the command.

## Attach to a running server

    sudo "$(uv python find 3.15)" -m profiling.sampling attach --mode wall -d 10 --flamegraph -o server.html <PID>

## Results from my test

- A script with a blocking `time.sleep(3)` inside an `async def` took 9 s instead of 3 s
  for 3 tasks, and Tachyon showed that function at 99.7% of samples.
- A FastAPI server with a blocking `/slow` route: attaching by PID for 10 s captured about
  10,000 samples at ~1 kHz. The `slow` function was the top hotspot at 74%.