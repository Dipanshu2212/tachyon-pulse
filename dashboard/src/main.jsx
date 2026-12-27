import React, { useCallback, useState } from "react";
import { createRoot } from "react-dom/client";
import FlameGraph from "./FlameGraph";
import { parseFolded } from "./folded";
import "./style.css";

const example = [
  "asyncio.run;serve;health 28",
  "asyncio.run;serve;block;blocking_dependency 42",
  "asyncio.run;serve;cooperative_wait 12",
  "background_worker;cpu_burst 18",
].join("\n");

function App() {
  const [profile, setProfile] = useState(() => parseFolded(example));
  const [filename, setFilename] = useState("Example profile");
  const [search, setSearch] = useState("");
  const [frame, setFrame] = useState(null);
  const [error, setError] = useState("");
  const [resetKey, setResetKey] = useState(0);
  const onFrame = useCallback((selected) => setFrame(selected), []);

  async function loadFile(event) {
    const file = event.target.files?.[0];
    if (!file) return;
    try {
      const parsed = parseFolded(await file.text());
      setProfile(parsed);
      setFilename(file.name);
      setFrame(null);
      setSearch("");
      setError("");
    } catch (problem) {
      setError(problem.message);
    } finally {
      event.target.value = "";
    }
  }

  return (
    <main>
      <header>
        <div className="brand"><span className="mark">∿</span> TachyonPulse</div>
        <span className="status">Static profile explorer</span>
      </header>
      <section className="intro">
        <p className="eyebrow">PROFILE WORKSPACE</p>
        <h1>Flamegraph explorer</h1>
        <p>Inspect stack samples and select a frame to explore its contribution.</p>
      </section>
      <section className="panel">
        <div className="toolbar">
          <div><strong>{filename}</strong><small>{profile.value.toLocaleString()} samples</small></div>
          <label className="upload">Open folded profile<input type="file" accept=".folded,.txt,.collapsed" onChange={loadFile} /></label>
        </div>
        {error && <p role="alert" className="error">{error}</p>}
        <div className="controls">
          <input aria-label="Search frames" placeholder="Search frames…" value={search} onChange={(event) => setSearch(event.target.value)} />
          <button onClick={() => { setResetKey((key) => key + 1); setFrame(null); }}>Reset zoom</button>
        </div>
        <FlameGraph profile={profile} search={search} resetKey={resetKey} onFrame={onFrame} />
        <p className="details">{frame ? `${frame.name} · ${frame.value.toLocaleString()} samples` : "Select a frame to inspect its sample count."}</p>
      </section>
    </main>
  );
}

createRoot(document.getElementById("root")).render(<App />);
