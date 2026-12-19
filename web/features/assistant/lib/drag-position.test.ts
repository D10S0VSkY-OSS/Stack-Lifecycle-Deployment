// @vitest-environment jsdom
import { describe, expect, it } from "vitest";
import {
  LAUNCHER_SIZE,
  insideWindow,
  panelAnchor,
  stretchFor,
  besideBox,
  followLauncher,
  resized,
  inRoom,
  sidebarEdge,
  viewport,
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

describe("the sidebar", () => {
  const dock = (position: string, right: number) => {
    document.body.innerHTML = `<aside class="sld-sidebar" style="position:${position}"></aside>`;
    const sidebar = document.querySelector(".sld-sidebar") as HTMLElement;
    sidebar.getBoundingClientRect = () => ({ right }) as DOMRect;
  };

  it("is never covered: its width is out of the assistant's room", () => {
    Object.defineProperty(document.documentElement, "clientWidth", { value: 1200, configurable: true });
    dock("sticky", 256);
    expect(viewport()[0]).toBe(944);
    const wide = panelAnchor({ right: 900, bottom: 24 }, viewport()[0], 900);
    expect(1200 - wide.right - 400).toBeGreaterThanOrEqual(256);
    expect(inRoom({ left: 300, right: 700, top: 10 })).toEqual({ left: 44, right: 444, top: 10 });
  });

  it("takes no room as a phone drawer", () => {
    dock("fixed", 256);
    expect(sidebarEdge()).toBe(0);
  });
});
