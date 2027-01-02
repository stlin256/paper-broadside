// One clock for the illustration, gallery and detail views. Time advances
// only while a visible surface needs animation, so resuming never jumps.
export const reduced = matchMedia("(prefers-reduced-motion: reduce)");
export const compact = matchMedia("(max-width: 850px), (pointer: coarse)");
export let seconds = 0;
let paused = reduced.matches;
let frame = 0,
  previous = 0;
const renderers = new Map<Element, () => void>();
const visible = new Set<Element>();
const observer = new IntersectionObserver((entries) => {
  for (const entry of entries) {
    if (entry.isIntersecting && renderers.has(entry.target)) visible.add(entry.target);
    else visible.delete(entry.target);
  }
  schedule();
});

function schedule() {
  if (paused || document.hidden || !visible.size) {
    cancelAnimationFrame(frame);
    frame = previous = 0;
  } else if (!frame) {
    frame = requestAnimationFrame(tick);
  }
}

function tick(now: number) {
  frame = 0;
  const elapsed = now - previous;
  if (elapsed >= 1000 / 30 - 1) {
    seconds += Math.min(64, elapsed) / 1000;
    previous = now;
    for (const target of visible) renderers.get(target)!();
  }
  schedule();
}

export function animateVisible(target: Element, draw: () => void) {
  renderers.set(target, draw);
  observer.observe(target);
  return () => {
    observer.unobserve(target);
    visible.delete(target);
    renderers.delete(target);
    schedule();
  };
}

export function motionControls() {
  const buttons = document.querySelectorAll<HTMLButtonElement>("[data-motion]");
  function setPaused(value: boolean) {
    paused = value;
    for (const button of buttons) {
      const label = value ? "播放点阵动画" : "暂停点阵动画";
      button.title = label;
      button.setAttribute("aria-label", label);
      button.toggleAttribute("data-paused", value);
    }
    schedule();
  }
  for (const button of buttons) button.onclick = () => setPaused(!paused);
  reduced.addEventListener("change", () => setPaused(reduced.matches));
  document.addEventListener("visibilitychange", schedule);
  setPaused(paused);
}
