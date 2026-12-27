import React, { useEffect, useRef } from "react";
import { select } from "d3";
import { flamegraph } from "d3-flame-graph";
import "d3-flame-graph/dist/d3-flamegraph.css";

export default function FlameGraph({ profile, search, resetKey, onFrame }) {
  const container = useRef(null);
  const chart = useRef(null);

  useEffect(() => {
    const element = container.current;
    const graph = flamegraph()
      .width(element.clientWidth)
      .cellHeight(26)
      .transitionDuration(150)
      .onClick((frame) => onFrame(frame.data));
    chart.current = graph;
    // The chart mutates its input, so keep the parsed profile reusable.
    select(element).datum(structuredClone(profile)).call(graph);
    const resize = new ResizeObserver(() => {
      graph.width(element.clientWidth);
      select(element).call(graph);
    });
    resize.observe(element);
    return () => {
      resize.disconnect();
      graph.destroy();
      select(element).selectAll("*").remove();
      chart.current = null;
    };
  }, [profile, onFrame]);

  useEffect(() => {
    if (search) chart.current?.search(search);
    else chart.current?.clear();
  }, [search, profile]);

  useEffect(() => {
    chart.current?.resetZoom();
  }, [resetKey]);

  return <div className="graph" ref={container} />;
}
