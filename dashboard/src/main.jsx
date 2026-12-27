import React, { useCallback, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import FlameGraph from "./FlameGraph";
import { parseFolded, summarizeSearch } from "./folded";
import "./style.css";

const example = [
  "asyncio.run;serve;health 28",
  "asyncio.run;serve;block;blocking_dependency 42",
  "asyncio.run;serve;cooperative_wait 12",
  "background_worker;cpu_burst 18",
].join("\n");

function formatPct(value, total) {
  return total > 0 ? `${((100 * value) / total).toFixed(1)}%` : "0.0%";
}

function App() {
  const [profile, setProfile] = useState(() => parseFolded(example));
  const [filename, setFilename] = useState("Example profile");
  const [search, setSearch] = useState("");
  const [selectedFrame, setSelectedFrame] = useState(null);
  const [hoveredFrame, setHoveredFrame] = useState(null);
  const [error, setError] = useState("");
  const [resetKey, setResetKey] = useState(0);
  const onFrame = useCallback((selected) => setSelectedFrame(selected), []);
  const onHover = useCallback((hovered) => setHoveredFrame(hovered), []);
  const searchSummary = useMemo(
    () => summarizeSearch(profile, search),
    [profile, search]
  );

  const activeFrame = hoveredFrame || selectedFrame;

  async function loadFile(event) {
    const input = event.target;
    const file = input.files?.[0];
    if (!file) return;
    try {
      setProfile(parseFolded(await file.text()));
      setFilename(file.name);
      setSelectedFrame(null);
      setHoveredFrame(null);
      setSearch("");
      setError("");
    } catch (problem) {
      setError(problem.message);
    } finally {
      input.value = "";
    }
  }

  function resetZoom() {
    setResetKey((key) => key + 1);
    setSelectedFrame(null);
  }

  return (
    <main className="workspace">
      <div className="page-heading">
        <div>
          <h1>Profile explorer</h1>
          <p>Inspect sampled call stacks in a folded profile.</p>
        </div>
        <label className="file-action">
          Open profile
          <input type="file" accept=".folded,.txt,.collapsed" onChange={loadFile} />
        </label>
      </div>
      {error && <p role="alert" className="error">{error}</p>}
      <section className="panel" aria-label="Flamegraph">
        <div className="panel-heading">
          <div className="profile-info">
            <h2>{filename}</h2>
            <p>
              {profile.value.toLocaleString()} samples
              {searchSummary && (
                <span className="search-summary">
                  {" · "}Matches: {searchSummary.frames} {searchSummary.frames === 1 ? "frame" : "frames"} ·{" "}
                  {searchSummary.samples.toLocaleString()} samples ({formatPct(searchSummary.samples, profile.value)})
                </span>
              )}
            </p>
          </div>
          <div className="controls">
            <input
              type="search"
              aria-label="Search frames"
              placeholder="Search frames"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
            {selectedFrame && <button type="button" onClick={resetZoom}>Reset zoom</button>}
          </div>
        </div>
        <FlameGraph
          profile={profile}
          search={search}
          resetKey={resetKey}
          onFrame={onFrame}
          onHover={onHover}
        />
        <div className="details" aria-live="polite">
          {activeFrame ? (
            <>
              <div className="details-primary">
                <strong>{activeFrame.name}</strong>
                <span>
                  {activeFrame.value.toLocaleString()} samples ·{" "}
                  {formatPct(activeFrame.value, profile.value)} total ·{" "}
                  {formatPct(activeFrame.self, profile.value)} self
                </span>
              </div>
              {activeFrame.path.length > 1 && (
                <div className="breadcrumb" title={activeFrame.path.join(" › ")}>
                  {activeFrame.path.join(" › ")}
                </div>
              )}
            </>
          ) : (
            <span>Hover a frame to inspect sample counts, or select one to zoom into its call stack.</span>
          )}
        </div>
      </section>
    </main>
  );
}

createRoot(document.getElementById("root")).render(<App />);
