import { describe, expect, it } from "vitest";
import { drawing, HEIGHT, WIDTH } from "./drawing";
import { TEMPLATES, type TemplateId } from "./templates";

const at = (id: TemplateId) => new Map(drawing(TEMPLATES[id]([])).steps.map((s) => [s.key, s]));

describe("drawing", () => {
  it("draws a promotion as one level line, left to right", () => {
    const { steps, lines } = drawing(TEMPLATES.promote([]));
    expect(steps.map((s) => s.environment ?? s.kind)).toEqual(["dev", "pre", "approval", "pro"]);
    expect(new Set(steps.map((s) => s.y))).toEqual(new Set([HEIGHT / 2]));
    expect(lines).toHaveLength(3);
  });

  it("keeps what follows a branch on that branch", () => {
    const steps = at("blueGreen");
    expect(steps.get("switch_traffic")!.y).toBeLessThan(steps.get("rollback_green")!.y);
    expect(steps.get("retire_blue")!.y).toBe(steps.get("switch_traffic")!.y);
  });

  it("fits every template in the picture without touching steps", () => {
    for (const id of Object.keys(TEMPLATES) as TemplateId[]) {
      const { steps, tile } = drawing(TEMPLATES[id]([]));
      for (const s of steps) {
        expect(s.x - tile / 2).toBeGreaterThanOrEqual(0);
        expect(s.x + tile / 2).toBeLessThanOrEqual(WIDTH);
        for (const o of steps)
          if (o !== s) expect(Math.max(Math.abs(o.x - s.x), Math.abs(o.y - s.y))).toBeGreaterThan(tile);
      }
    }
  });

  it("survives a cycle and an empty workflow", () => {
    expect(drawing({ a: { needs: ["b"] }, b: { needs: ["a"] } }).steps).toHaveLength(2);
    expect(drawing({}).steps).toEqual([]);
  });
});
