import { subjects, subfields } from "./field-shapes";
import type { Group, Item } from "./swarm-layout";

export type Point = { x: number; y: number };
export const mix = (a: number, b: number, t: number) => a + (b - a) * t;
export const bound = (n: number, max = 1, min = 0) => Math.max(min, Math.min(max, n));
export function ease(a: number, b: number, value: number) {
  const t = bound((value - a) / (b - a));
  return t * t * (3 - 2 * t);
}

export const isDiscipline = (code?: string) => !!code && /^\d{2}$/.test(code);

// The main atlas drills into subfields. The other views cross-reference
// issues and disciplines without counting a case for each publication.
export function breakdown(group: Group) {
  const parts = new Map<string, Item[]>();
  for (const item of group.items) {
    const name = isDiscipline(group.code) ? subfields[item.subfield!]
      : group.code ? item.category : subjects[item.field ?? "pending"][0];
    if (!parts.has(name)) parts.set(name, []);
    parts.get(name)!.push(item);
  }
  return Array.from(parts, ([name, items]) => ({ name, items })).sort(
    (a, b) => b.items.length - a.items.length,
  );
}

// Center short rows. Keep the most populous categories close to the
// camera, even when the viewport is too narrow to fit the entire field.
export function positions(n: number, width: number, height: number, topics: boolean) {
  const aspect = bound(width / height, 2.4, 0.55);
  let cols = bound(Math.round(Math.sqrt(n * aspect * (topics ? 0.68 : 0.61))), n, 1);
  const rows = Math.ceil(n / cols);
  cols = Math.ceil(n / rows);
  const dx = topics ? bound(width / (cols + 0.17), 345, 218) : 282;
  const dy = topics ? bound(height / rows, 250, 158) : 164;
  const points: Point[] = [];
  for (let row = 0; row < rows; row++) {
    const count = Math.round(((row + 1) * n) / rows) - Math.round((row * n) / rows);
    const offset = cols > 1 && rows > 1 && count > 1 ? ((row % 2) - 0.5) * (topics ? 0.16 : 0.5) : 0;
    for (let j = 0; j < count; j++) {
      points.push({
        x: (j - (count - 1) / 2 + offset) * dx,
        y: (row - (rows - 1) / 2) * dy,
      });
    }
  }
  // Populate the title wall in rings, so the initial records stay in frame
  // as their titles expand from the central area into full-width rows.
  points.sort((a, b) => Math.hypot(a.x, a.y) - Math.hypot(b.x, b.y));
  return points;
}
