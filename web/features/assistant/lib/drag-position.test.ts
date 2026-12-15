import { describe, expect, it } from "vitest";
import {
  LAUNCHER_SIZE,
  insideWindow,
  panelAnchor,
  stretchFor,
  besideBox,
  followLauncher,
  resized,
} from "./drag-position";

describe("insideWindow", () => {
  it("pulls a stored place back inside a smaller window", () => {
    expect(insideWindow({ right: 2000, bottom: -40 }, 800, 600)).toEqual({
      right: 800 - LAUNCHER_SIZE - 8,
      bottom: 8,
    });
  });
});

describe("stretchFor", () => {
  it("stretches with speed, up to a limit, and not at all when still", () => {
    expect(stretchFor(0, 0)).toEqual({ x: 0, y: 0 });
    expect(stretchFor(10, 0).x).toBeGreaterThan(0);
    expect(stretchFor(-500, 500)).toEqual({ x: 0.22, y: 0.22 });
  });
});

describe("panelAnchor", () => {
  it("opens in the launcher's place, which it replaces", () => {
    expect(panelAnchor({ right: 24, bottom: 24 }, 1440, 900)).toEqual({ right: 24, bottom: 24 });
  });

  it("stays on screen when the launcher sits near the top", () => {
    expect(panelAnchor({ right: 24, bottom: 780 }, 1440, 900)).toEqual({ right: 24, bottom: 292 });
  });

  it("stays on screen in a small window", () => {
    const anchor = panelAnchor({ right: 300, bottom: 200 }, 500, 450);
    expect(anchor.right + Math.min(400, 484) + 8).toBeLessThanOrEqual(500);
    expect(anchor.bottom).toBeGreaterThanOrEqual(8);
  });
});

describe("besideBox", () => {
  it("opens left of a box on the right, right of a box on the left, else over it", () => {
    const [w, h] = [1600, 1000];
    expect(besideBox({ left: 900, right: 1500, top: 100 }, w, h).right).toBe(1600 - 900 + 12);
    expect(besideBox({ left: 50, right: 600, top: 100 }, w, h).right).toBe(1600 - 600 - 12 - 400);
    expect(besideBox({ left: 100, right: 1500, top: 100 }, w, h).right).toBe(100);
    expect(besideBox({ left: 900, right: 1500, top: 100 }, w, h).bottom).toBe(300);
  });
});

describe("the launcher glued to its panel", () => {
  const view: [number, number] = [1600, 1000];
  it("keeps the offset while the panel fits, stays on screen when it does not", () => {
    const offset = { right: 0, bottom: 0 };
    expect(followLauncher({ right: 100, bottom: 24 }, offset, view)).toEqual({
      right: 100,
      bottom: 24,
    });
    const high = followLauncher({ right: 100, bottom: 900 }, offset, view);
    expect(high.bottom).toBe(view[1] - 600 - 8);
  });

  it("resizes from the top-left grip", () => {
    expect(resized({ width: 400, height: 600 }, -100, 50, ...view)).toEqual({
      width: 500,
      height: 550,
    });
    expect(resized({ width: 400, height: 600 }, 500, 500, ...view)).toEqual({
      width: 320,
      height: 360,
    });
  });
});
