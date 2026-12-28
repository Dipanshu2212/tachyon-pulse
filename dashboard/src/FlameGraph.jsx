import React, { useEffect, useRef } from "react";
import { select } from "d3";
import { flamegraph } from "d3-flame-graph";
import "d3-flame-graph/dist/d3-flamegraph.css";
import { selfSamples } from "./folded";

function formatPct(value, total) {
  return total > 0 ? `${((100 * value) / total).toFixed(1)}%` : "0.0%";
}

function buildFrameInfo(d3Node) {
  const data = d3Node.data;
  const self = selfSamples(data);
  const path = d3Node
    .ancestors()
    .reverse()
    .slice(1)
    .map((node) => node.data.name);
  return { name: data.name, value: data.value, self, path };
}

function applyLabelPercents(element, total) {
  if (!element || !total) return;
  select(element)
    .selectAll("g.frame")
    .each(function (d) {
      const label = this.querySelector(".d3-flame-graph-label");
      if (!label) return;
      const rect = this.querySelector("rect");
      const width = rect ? Number(rect.getAttribute("width")) : 0;
      if (d && d.depth > 0 && width >= 110) {
        label.setAttribute("data-pct", formatPct(d.data.value, total));
      } else {
        label.removeAttribute("data-pct");
      }
    });
}

export default function FlameGraph({ profile, search, resetKey, onFrame, onHover }) {
  const container = useRef(null);
  const chart = useRef(null);
  const totalRef = useRef(profile.value);

  useEffect(() => {
    totalRef.current = profile.value;
    const element = container.current;
    const graph = flamegraph()
      .width(element.clientWidth)
      .cellHeight(26)
      .transitionDuration(150)
      .sort((a, b) => b.value - a.value || a.data.name.localeCompare(b.data.name))
      .setSearchMatch((frame, query) =>
        frame.depth > 0 && frame.data.name.toLowerCase().includes(query.trim().toLowerCase())
      )
      .setLabelHandler((d) => {
        const self = selfSamples(d.data);
        const total = totalRef.current;
        return `${d.data.name} — ${d.data.value.toLocaleString()} samples (${formatPct(d.data.value, total)} total · ${formatPct(self, total)} self)`;
      })
      .onHover((frame) => {
        if (!onHover) return;
        onHover(frame && frame.depth > 0 ? buildFrameInfo(frame) : null);
      })
      .onClick((frame) => {
        onFrame(frame.depth === 0 ? null : buildFrameInfo(frame));
        requestAnimationFrame(() => applyLabelPercents(element, totalRef.current));
      });
    chart.current = graph;
    // The chart mutates its input, so keep the parsed profile reusable.
    select(element).datum(structuredClone(profile)).call(graph);
    requestAnimationFrame(() => applyLabelPercents(element, totalRef.current));

    const resize = new ResizeObserver(() => {
      graph.width(element.clientWidth);
      graph.update();
      requestAnimationFrame(() => applyLabelPercents(element, totalRef.current));
    });
    resize.observe(element);
    return () => {
      resize.disconnect();
      graph.destroy();
      select(element).selectAll("*").remove();
      chart.current = null;
    };
  }, [profile, onFrame, onHover]);

  useEffect(() => {
    if (search.trim()) chart.current?.search(search.trim());
    else chart.current?.clear();
    requestAnimationFrame(() => applyLabelPercents(container.current, totalRef.current));
  }, [search, profile]);

  useEffect(() => {
    chart.current?.resetZoom();
    requestAnimationFrame(() => applyLabelPercents(container.current, totalRef.current));
  }, [resetKey]);

  return (
    <div
      className="graph"
      ref={container}
      onMouseLeave={() => onHover?.(null)}
    />
  );
}
