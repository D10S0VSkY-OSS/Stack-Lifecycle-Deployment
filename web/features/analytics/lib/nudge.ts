/** Moving and resizing grid boxes from the keyboard (arrows, Shift + arrows). */
export type Box = { i: string; x: number; y: number; w: number; h: number };

export const COLUMNS = 12;
const MIN = { w: 2, h: 2 };
const MAX_H = 20;

const STEPS: Record<string, [number, number]> = {
  ArrowLeft: [-1, 0],
  ArrowRight: [1, 0],
  ArrowUp: [0, -1],
  ArrowDown: [0, 1],
};

const clamp = (value: number, low: number, high: number) => Math.min(high, Math.max(low, value));

function moved(box: Box, dx: number, dy: number): Box {
  return { ...box, x: clamp(box.x + dx, 0, COLUMNS - box.w), y: Math.max(0, box.y + dy) };
}

function resized(box: Box, dx: number, dy: number): Box {
  return {
    ...box,
    w: clamp(box.w + dx, MIN.w, COLUMNS - box.x),
    h: clamp(box.h + dy, MIN.h, MAX_H),
  };
}

/** The layout after one key press on box `id`, or null when the key does nothing. */
export function nudge(layout: Box[], id: string, key: string, resize: boolean): Box[] | null {
  const step = STEPS[key];
  const box = layout.find((b) => b.i === id);
  if (!step || !box) return null;
  const next = (resize ? resized : moved)(box, step[0], step[1]);
  const same = next.x === box.x && next.y === box.y && next.w === box.w && next.h === box.h;
  return same ? null : layout.map((b) => (b.i === id ? next : b));
}
