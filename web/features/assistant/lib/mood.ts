/** How the assistant looks: decorative only, the chat itself says what is happening. */
export type Mood = "idle" | "counting" | "angry" | "sleeping" | "worried";

/** A reply that takes this long makes the assistant cross. */
export const ANGRY_AFTER_MS = 20_000;
/** With the chat closed and nobody moving, the assistant dozes off after this. */
export const SLEEP_AFTER_MS = 60_000;

type State = {
  running: boolean;
  busyMs: number;
  idleMs: number;
  open: boolean;
  /** Unread notices: problems the assistant has not shared yet. */
  unread?: number;
};

/** Doing sums while replying (cross if it drags on), asleep when left alone, worried while
 * notices wait unread. */
export function moodOf({ running, busyMs, idleMs, open, unread = 0 }: State): Mood {
  if (running) return busyMs >= ANGRY_AFTER_MS ? "angry" : "counting";
  if (!open && idleMs >= SLEEP_AFTER_MS) return "sleeping";
  return unread > 0 ? "worried" : "idle";
}

/** Where the eyes look: the pointer's direction from the assistant, each axis in -1..1. */
export function gaze(from: { x: number; y: number }, to: { x: number; y: number }) {
  const dx = to.x - from.x;
  const dy = to.y - from.y;
  const reach = Math.max(Math.hypot(dx, dy), 120); // close by, the eyes move less
  return { x: dx / reach, y: dy / reach };
}
