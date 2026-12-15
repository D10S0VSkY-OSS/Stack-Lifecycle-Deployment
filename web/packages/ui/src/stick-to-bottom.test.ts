import { describe, expect, it } from "vitest";
import { isNearBottom, pinnedAfterScroll } from "./stick-to-bottom";

const box = (scrollTop: number) => ({ scrollTop, scrollHeight: 1000, clientHeight: 400 });

describe("stick to bottom", () => {
  it("counts the last 40 px as the bottom", () => {
    expect(isNearBottom(box(600))).toBe(true);
    expect(isNearBottom(box(560))).toBe(true);
    expect(isNearBottom(box(559))).toBe(false);
  });

  it("unpins only when the reader scrolls up away from the end", () => {
    expect(pinnedAfterScroll(true, box(300), 600)).toBe(false);
    expect(pinnedAfterScroll(true, box(580), 600)).toBe(true);
  });

  it("keeps the state while a jump travels down, and re-pins at the end", () => {
    expect(pinnedAfterScroll(true, box(300), 100)).toBe(true);
    expect(pinnedAfterScroll(false, box(300), 100)).toBe(false);
    expect(pinnedAfterScroll(false, box(600), 300)).toBe(true);
  });
});
