// Trackpad inertia arriving at the top is still part of the list scroll.
// Never let one large wheel event or a few stray pixels switch views.
export function listResistance() {
  let travel = 0, last = -Infinity, blockedUntil = -Infinity;
  function reset(now = -Infinity) {
    travel = 0;
    blockedUntil = now + 180;
  }
  function pull(pixels, now) {
    if (now < blockedUntil) return 0;
    if (now - last > 260) travel = 0;
    last = now;
    travel += Math.min(90, Math.max(0, pixels));
    return Math.min(1, travel / 220);
  }
  return { pull, reset };
}
