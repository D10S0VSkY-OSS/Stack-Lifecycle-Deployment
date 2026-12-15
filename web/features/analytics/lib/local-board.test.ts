import { describe, expect, it } from "vitest";
import { placed } from "./local-board";

describe("board placement", () => {
  it("keeps saved places and stacks unplaced charts at the bottom", () => {
    const items = [
      { i: "a", x: 0, y: 0, w: 6, h: 4 },
      { i: "b", x: 6, y: 0, w: 6, h: 4 },
      { i: "new1", x: 0, y: -1, w: 6, h: 4 },
      { i: "new2", x: 0, y: -1, w: 6, h: 4 },
    ];
    const saved = { b: { i: "b", x: 0, y: 4, w: 12, h: 3 } };
    expect(placed(items, saved).map((box) => [box.i, box.y])).toEqual([
      ["a", 0],
      ["b", 4],
      ["new1", 7],
      ["new2", 11],
    ]);
  });
});
