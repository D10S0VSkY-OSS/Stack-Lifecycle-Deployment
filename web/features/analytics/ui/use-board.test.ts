import { describe, expect, it } from "vitest";
import type { Dashboard } from "../contracts";
import { withoutSeededKpis } from "./use-board";

const chart = (id: string, type: string, y: number) =>
  ({ id, spec: { type, title: id }, layout: { x: 0, y, w: 4, h: 4 } }) as Dashboard["charts"][number];

describe("withoutSeededKpis", () => {
  it("drops the insight board's single numbers and moves the charts up", () => {
    const board = { id: "b", kind: "insight", charts: [chart("k", "kpi", 0), chart("p", "pie", 2)] };
    const result = withoutSeededKpis(board as Dashboard);
    expect(result.charts.map((c) => [c.id, c.layout.y])).toEqual([["p", 0]]);
  });

  it("keeps a person's own boards as they are", () => {
    const board = { id: "b", kind: "custom", charts: [chart("k", "kpi", 3)] } as unknown as Dashboard;
    expect(withoutSeededKpis(board)).toBe(board);
  });
});
