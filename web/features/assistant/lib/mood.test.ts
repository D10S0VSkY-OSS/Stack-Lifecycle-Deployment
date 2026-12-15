import { describe, expect, it } from "vitest";
import { ANGRY_AFTER_MS, SLEEP_AFTER_MS, gaze, moodOf } from "./mood";

const base = { running: false, busyMs: 0, idleMs: 0, open: false };

describe("moodOf", () => {
  it("does sums while replying and gets cross when the reply drags on", () => {
    expect(moodOf({ ...base, running: true })).toBe("counting");
    expect(moodOf({ ...base, running: true, busyMs: ANGRY_AFTER_MS })).toBe("angry");
  });

  it("sleeps only with the chat closed and nobody around", () => {
    expect(moodOf({ ...base, idleMs: SLEEP_AFTER_MS })).toBe("sleeping");
    expect(moodOf({ ...base, idleMs: SLEEP_AFTER_MS, open: true })).toBe("idle");
    expect(moodOf({ ...base, idleMs: SLEEP_AFTER_MS - 1 })).toBe("idle");
  });

  it("worries while notices wait unread, but sleep and work come first", () => {
    expect(moodOf({ ...base, unread: 2 })).toBe("worried");
    expect(moodOf({ ...base, unread: 2, idleMs: SLEEP_AFTER_MS })).toBe("sleeping");
    expect(moodOf({ ...base, unread: 2, running: true })).toBe("counting");
  });
});

describe("gaze", () => {
  it("points at the pointer and never leaves the eye", () => {
    expect(gaze({ x: 0, y: 0 }, { x: 1000, y: 0 })).toEqual({ x: 1, y: 0 });
    const near = gaze({ x: 0, y: 0 }, { x: 30, y: -40 });
    expect(near.x).toBeCloseTo(0.25);
    expect(near.y).toBeCloseTo(-1 / 3);
  });
});
