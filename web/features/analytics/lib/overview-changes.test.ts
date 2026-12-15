import { describe, expect, it, vi } from "vitest";
import type { DashboardsApi } from "../api";
import type { Dashboard, DashboardChart } from "../contracts";
import { applyOverviewChange, moved, parseOverviewChange, reflow } from "./overview-changes";

const chart = (id: string, x: number, y: number, w = 6, type = "bar"): DashboardChart => ({
  id,
  spec: { type: type as "bar", title: id, query: { metric: "runs" }, options: {} },
  layout: { x, y, w, h: 4 },
});
const board: Dashboard = {
  id: "b",
  name: "Insights",
  kind: "insight",
  squad: "*",
  editable: true,
  charts: [chart("k", 0, 0, 3, "kpi"), chart("a", 0, 2), chart("b", 6, 2), chart("c", 0, 6, 12)],
};

describe("overview changes", () => {
  it("parses only well-formed actions", () => {
    const spec = { type: "map", title: "R", query: { metric: "deployments" } };
    expect(parseOverviewChange({ action: "overview_add_chart", spec })).toMatchObject({
      kind: "add",
    });
    expect(
      parseOverviewChange({ action: "overview_add_chart", spec: { ...spec, type: "kpi" } }),
    ).toBeNull();
    expect(
      parseOverviewChange({ action: "overview_color_chart", chart: "a", color: "success" }),
    ).toEqual({ kind: "color", chart: "a", color: "success" });
    expect(
      parseOverviewChange({ action: "overview_color_chart", chart: "a", color: "red" }),
    ).toBeNull();
    expect(
      parseOverviewChange({ action: "overview_move_chart", chart: "a", position: 0 }),
    ).toBeNull();
    expect(parseOverviewChange({ action: "overview_remove_chart", chart: "../x" })).toBeNull();
    expect(parseOverviewChange({ action: "constructor" })).toBeNull();
  });

  it("reflows in order, keeping sizes and wrapping at twelve columns", () => {
    expect(reflow([chart("a", 6, 9), chart("b", 0, 0, 12), chart("c", 0, 0)])).toEqual([
      { i: "a", x: 0, y: 0, w: 6, h: 4 },
      { i: "b", x: 0, y: 4, w: 12, h: 4 },
      { i: "c", x: 0, y: 8, w: 6, h: 4 },
    ]);
  });

  it("moves a chart first, below the hidden KPIs", () => {
    expect(moved(board, board.charts[3]!, 1).map((box) => [box.i, box.x, box.y])).toEqual([
      ["c", 0, 4],
      ["a", 0, 8],
      ["b", 6, 8],
    ]);
  });

  it("recolours with the chart's own spec and refuses unknown charts", async () => {
    const api = { updateChart: vi.fn() } as unknown as DashboardsApi;
    await applyOverviewChange(api, board, { kind: "color", chart: "a", color: "#22C55E" });
    expect(api.updateChart).toHaveBeenCalledWith(
      "b",
      "a",
      expect.objectContaining({ options: { color: "#22C55E" } }),
    );
    await expect(
      applyOverviewChange(api, board, { kind: "remove", chart: "zz" }),
    ).rejects.toThrow();
  });

  it("undoes each change from the board as it was", async () => {
    const api = {
      addChart: vi.fn(async () => ({ id: "new" })),
      removeServerChart: vi.fn(async () => undefined),
      updateChart: vi.fn(async () => undefined),
      placeServerCharts: vi.fn(async () => undefined),
    } as unknown as DashboardsApi;
    const spec = board.charts[1]!.spec;
    await (
      await applyOverviewChange(api, board, { kind: "add", spec })
    )();
    expect(api.removeServerChart).toHaveBeenCalledWith("b", "new");
    await (
      await applyOverviewChange(api, board, { kind: "color", chart: "a", color: "danger" })
    )();
    expect(api.updateChart).toHaveBeenLastCalledWith("b", "a", spec);
    await (
      await applyOverviewChange(api, board, { kind: "move", chart: "c", position: 1 })
    )();
    expect(api.placeServerCharts).toHaveBeenLastCalledWith(
      "b",
      board.charts.map((c) => ({ i: c.id, ...c.layout })),
    );
    await (
      await applyOverviewChange(api, board, { kind: "remove", chart: "a" })
    )();
    expect(api.placeServerCharts).toHaveBeenLastCalledWith("b", [
      { i: "new", ...board.charts[1]!.layout },
    ]);
  });
});
