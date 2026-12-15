import { describe, expect, it } from "vitest";
import { nudge } from "./nudge";

const layout = [
  { i: "a", x: 0, y: 0, w: 6, h: 4 },
  { i: "b", x: 6, y: 0, w: 6, h: 4 },
];

describe("nudge", () => {
  it("moves with arrows and keeps the box inside the twelve columns", () => {
    expect(nudge(layout, "a", "ArrowRight", false)?.[0]).toMatchObject({ x: 1, y: 0 });
    expect(nudge(layout, "a", "ArrowDown", false)?.[0]).toMatchObject({ y: 1 });
    expect(nudge(layout, "a", "ArrowLeft", false)).toBeNull();
    expect(nudge(layout, "b", "ArrowRight", false)).toBeNull();
  });

  it("resizes with Shift and respects the minimum and the right edge", () => {
    expect(nudge(layout, "a", "ArrowRight", true)?.[0]).toMatchObject({ w: 7 });
    expect(nudge(layout, "a", "ArrowUp", true)?.[0]).toMatchObject({ h: 3 });
    expect(nudge(layout, "b", "ArrowRight", true)).toBeNull();
    const small = [{ i: "c", x: 0, y: 0, w: 2, h: 2 }];
    expect(nudge(small, "c", "ArrowLeft", true)).toBeNull();
  });

  it("ignores other keys and unknown boxes", () => {
    expect(nudge(layout, "a", "Enter", false)).toBeNull();
    expect(nudge(layout, "zz", "ArrowDown", false)).toBeNull();
  });
});
