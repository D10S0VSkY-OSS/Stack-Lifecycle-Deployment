import { describe, expect, it } from "vitest";
import type { ChartSpec } from "../contracts";
import { fitShape } from "./chart-rules";

const spec = (type: ChartSpec["type"], query: Record<string, unknown>): ChartSpec => ({
  type,
  title: "",
  query,
  options: {},
});

describe("fitShape", () => {
  it("drops dimension and grain from a KPI", () => {
    const fitted = fitShape(spec("kpi", { metric: "runs", dimension: "squad", grain: "day" }));
    expect(fitted.query).toMatchObject({ dimension: null, grain: null });
  });

  it("gives a pie a dimension the metric allows and no grain", () => {
    const fitted = fitShape(spec("pie", { metric: "cost", dimension: "status", grain: "week" }));
    expect(fitted.query).toMatchObject({ dimension: "squad", grain: null });
  });

  it("gives a line a grain, but never to cost", () => {
    expect(fitShape(spec("line", { metric: "runs" })).query).toMatchObject({ grain: "week" });
    expect(fitShape(spec("line", { metric: "cost" })).query).toMatchObject({ grain: null });
  });
});
