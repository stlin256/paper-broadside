// Full-window canvases compete with the rest of the page for GPU bandwidth.
// Cap total pixels as well as DPR, including on large laptop displays.
export function canvasRatio(width: number, height: number, dpr: number, compact: boolean) {
  const pixels = compact ? 900_000 : 1_800_000;
  return Math.min(dpr, compact ? 1.25 : 1.5, Math.sqrt(pixels / Math.max(1, width * height)));
}

// Sampling at a wider pitch reduces both model construction and projection.
// The same pitch stays in use throughout a transition so points never jump.
export function modelSpacing(detail: boolean, compact: boolean) {
  return detail ? (compact ? 4.5 : 3.4) : (compact ? 6.5 : 5.8);
}
