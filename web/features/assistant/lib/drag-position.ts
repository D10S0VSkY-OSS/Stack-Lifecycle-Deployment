/** Pure geometry for the floating assistant: where it sits, how it stretches, where its panel opens. */

export type Position = { right: number; bottom: number };
export type Stretch = { x: number; y: number };
export type Size = { width: number; height: number };

export const LAUNCHER_SIZE = 72;
const EDGE = 8;
const GAP = 12;
export const PANEL: Size = { width: 400, height: 600 };
export const MIN_PANEL: Size = { width: 320, height: 360 };
const MAX_STRETCH = 0.22;
const STRETCH_PER_PX = 0.012;
export const NUDGE_PX = 24;

export const KEY_STEP: Record<string, { right: number; bottom: number }> = {
  ArrowLeft: { right: NUDGE_PX, bottom: 0 },
  ArrowRight: { right: -NUDGE_PX, bottom: 0 },
  ArrowUp: { right: 0, bottom: NUDGE_PX },
  ArrowDown: { right: 0, bottom: -NUDGE_PX },
};

const clamp = (value: number, min: number, max: number) => Math.max(min, Math.min(max, value));

/** Keeps the launcher wholly inside the window, whatever was stored. */
export function insideWindow(position: Position, width: number, height: number): Position {
  return {
    right: clamp(position.right, EDGE, width - LAUNCHER_SIZE - EDGE),
    bottom: clamp(position.bottom, EDGE, height - LAUNCHER_SIZE - EDGE),
  };
}

/** Jelly: the faster the drag, the more the launcher stretches along the movement. */
export function stretchFor(dx: number, dy: number): Stretch {
  const axis = (delta: number) => clamp(Math.abs(delta) * STRETCH_PER_PX, 0, MAX_STRETCH);
  return { x: axis(dx), y: axis(dy) };
}

/** The panel's size inside a window of `width` x `height`. */
function fitted(size: Size, width: number, height: number): Size {
  return {
    width: Math.min(size.width, width - 2 * EDGE),
    height: Math.min(size.height, height - 2 * EDGE),
  };
}

function fitsIn(p: Position, size: Size, width: number, height: number): boolean {
  const { width: w, height: h } = fitted(size, width, height);
  return (
    p.right >= EDGE &&
    p.right + w + EDGE <= width &&
    p.bottom >= EDGE &&
    p.bottom + h + EDGE <= height
  );
}

/** Opening takes the assistant's place: the panel's corner sits where it was, kept on screen. */
export function panelAnchor(
  launcher: Position,
  width: number,
  height: number,
  size = PANEL,
): Position {
  const { width: w, height: h } = fitted(size, width, height);
  return {
    right: clamp(launcher.right, EDGE, width - w - EDGE),
    bottom: clamp(launcher.bottom, EDGE, height - h - EDGE),
  };
}

/** The launcher glued to the chat: the panel keeps its offset from the launcher while it fits. */
export function followLauncher(
  launcher: Position,
  offset: Position,
  [width, height]: [number, number],
  size = PANEL,
): Position {
  const kept = { right: launcher.right + offset.right, bottom: launcher.bottom + offset.bottom };
  return fitsIn(kept, size, width, height) ? kept : panelAnchor(launcher, width, height, size);
}

/** Dragging the top-left grip: left and up make it bigger; bounded by the window. */
export function resized(size: Size, dx: number, dy: number, width: number, height: number): Size {
  return {
    width: clamp(size.width - dx, MIN_PANEL.width, width - 2 * EDGE),
    height: clamp(size.height - dy, MIN_PANEL.height, height - 2 * EDGE),
  };
}

/** Where the page starts: the right edge of the docked sidebar; 0 when it is a phone drawer. */
export function sidebarEdge(): number {
  const sidebar = document.querySelector(".sld-sidebar");
  if (!sidebar || getComputedStyle(sidebar).position !== "sticky") return 0;
  return Math.max(0, sidebar.getBoundingClientRect().right);
}

/** The room the assistant may use, measured from the window's right edge (without
 *  scrollbars): everything but the sidebar, which it never covers. */
export function viewport(): [number, number] {
  const root = document.documentElement;
  return [root.clientWidth - sidebarEdge(), root.clientHeight];
}

/** A box in window coordinates, seen from where the assistant's room starts. */
export const inRoom = (box: Box, edge = sidebarEdge()): Box => ({
  ...box,
  left: box.left - edge,
  right: box.right - edge,
});

export type Box = { left: number; right: number; top: number };

/** The panel opens beside a box (e.g. the chart being explained): left, right, or over it. */
export function besideBox(box: Box, width: number, height: number, size = PANEL): Position {
  const { width: w, height: h } = fitted(size, width, height);
  const bottom = clamp(height - box.top - h, EDGE, height - h - EDGE);
  const left = { right: width - box.left + GAP, bottom };
  const right = { right: width - box.right - GAP - w, bottom };
  const fits = (p: Position) => p.right >= EDGE && p.right + w + EDGE <= width;
  return (
    [left, right].find(fits) ?? { right: clamp(width - box.right, EDGE, width - w - EDGE), bottom }
  );
}
