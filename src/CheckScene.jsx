import React, { useLayoutEffect, useRef } from "react";
import { useCurrentFrame } from "remotion";
import { drawScene } from "./checkMotion.mjs";

export function CheckScene({
  art,
  id = "starvla",
  value = 0,
  responsive = false,
}) {
  const frame = useCurrentFrame();
  const surface = useRef(null);
  useLayoutEffect(() => {
    if (!art) return;
    const node = surface.current;
    const effective = responsive
      ? node.getBoundingClientRect().width * (window.devicePixelRatio || 1)
      : 1200;
    const width = effective
      ? Math.max(540, Math.min(1200, Math.ceil(effective / 3) * 3))
      : 1200;
    if (node.width !== width) {
      node.width = width;
      node.height = (width * 2) / 3;
    }
    const g = node.getContext("2d");
    if (!g) return;
    g.setTransform(width / 1200, 0, 0, width / 1200, 0, 0);
    drawScene(g, id, art, frame, value);
  }, [frame, art, id, value, responsive]);
  return (
    <canvas
      ref={surface}
      aria-hidden="true"
      width={1200}
      height={800}
      style={{ width: "100%", height: "100%", display: "block" }}
    />
  );
}
