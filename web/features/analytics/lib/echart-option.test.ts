import type { ChartColours, ChartInput, EChartsOption } from "./chart-input";
import { toEChartsOption } from "./echart-option";

const colours: ChartColours = {
  palette: ["#c1", "#c2", "#c3", "#c4", "#c5", "#c6", "#c7", "#c8"],
  text: "#text",
  muted: "#muted",
  grid: "#grid",
  surface: "#surface",
};

type Series = Record<string, unknown> & { data: unknown[] };

const base: ChartInput = {
  type: "bar",
  title: "Cost by month",
  category_column: "month",
  value_columns: ["compute", "storage"],
  columns: ["month", "compute", "storage"],
  rows: [
    ["2026-01", 10, 30],
    ["2026-02", 20, -5],
  ],
};

function build(overrides: Partial<ChartInput>): EChartsOption {
  const option = toEChartsOption({ ...base, ...overrides }, colours);
  if (!option) throw new Error("expected an option");
  return option;
}

function seriesOf(option: EChartsOption): Series[] {
  return option.series as Series[];
}

function longRows(groups: number): ChartInput["rows"] {
  return Array.from({ length: groups }, (_, i) => ["2026-01", `svc${i}`, (i + 1) * 10]);
}

describe("toEChartsOption", () => {
  it("draws bars on one value axis with rounded value ends", () => {
    const option = build({});
    const [compute, storage] = seriesOf(option);
    expect(compute?.type).toBe("bar");
    expect(option.yAxis).toMatchObject({ type: "value" });
    expect(compute?.data[0]).toMatchObject({ itemStyle: { borderRadius: [4, 4, 0, 0] } });
    expect(storage?.data[1]).toMatchObject({ itemStyle: { borderRadius: [0, 0, 4, 4] } });
    expect(option.tooltip).toMatchObject({ trigger: "item" });
    expect(option.legend).toBeDefined();
  });

  it("swaps the axes for horizontal bars", () => {
    const option = build({ options: { horizontal: true } });
    expect(option.xAxis).toMatchObject({ type: "value" });
    expect(option.yAxis).toMatchObject({ type: "category", inverse: true });
  });

  it("stacks to 100 in percent mode", () => {
    const option = build({ options: { stacked: true, stack_mode: "percent" } });
    const [compute, storage] = seriesOf(option);
    expect(compute?.stack).toBe("total");
    expect(compute?.data[0]).toBe(25);
    expect(option.yAxis).toMatchObject({ max: 100 });
    expect(storage?.data[0]).toMatchObject({ value: 75 });
  });

  it("draws 2px lines with an axis tooltip and crosshair", () => {
    const option = build({ type: "line", value_columns: ["compute"] });
    const [line] = seriesOf(option);
    expect(line).toMatchObject({ type: "line", lineStyle: { width: 2 } });
    expect(option.tooltip).toMatchObject({ trigger: "axis", axisPointer: { type: "cross" } });
    expect(option.legend).toBeUndefined();
  });

  it("fills areas and resolves reference lines on the value axis", () => {
    const option = build({
      type: "area",
      value_columns: ["compute"],
      options: { reference_lines: [{ label: "avg", stat: "average" }] },
    });
    const [area] = seriesOf(option);
    expect(area?.areaStyle).toBeDefined();
    expect(area?.markLine).toMatchObject({ data: [{ name: "avg", yAxis: 15 }] });
  });

  it("draws a donut by default and a full pie on request", () => {
    const donut = seriesOf(build({ type: "pie" }))[0];
    const pie = seriesOf(build({ type: "pie", options: { donut: false } }))[0];
    expect(donut).toMatchObject({ type: "pie", radius: ["45%", "72%"] });
    expect(pie?.radius).toEqual(["0%", "72%"]);
  });

  it("orders funnel stages from largest to smallest", () => {
    const option = build({
      type: "funnel",
      value_columns: ["compute"],
      rows: [
        ["b", 5],
        ["a", 50],
      ],
    });
    const [funnel] = seriesOf(option);
    expect(funnel?.data.map((d) => (d as { name: string }).name)).toEqual(["a", "b"]);
  });

  it("nests treemap leaves under their parent", () => {
    const option = build({
      type: "treemap",
      group_column: "provider",
      columns: ["service", "provider", "cost"],
      category_column: "service",
      value_columns: ["cost"],
      rows: [
        ["EC2", "aws", 10],
        ["S3", "aws", 5],
        ["GCE", "gcp", 0],
      ],
    });
    const [treemap] = seriesOf(option);
    expect(treemap?.data).toEqual([
      { name: "aws", value: 15, children: expect.any(Array), itemStyle: { color: "#c1" } },
    ]);
  });

  it("floats waterfall changes on an invisible base and closes with a total", () => {
    const option = build({
      type: "waterfall",
      value_columns: ["compute"],
      rows: [
        ["start", 100],
        ["cut", -30],
      ],
      options: { total_categories: ["start"] },
    });
    const [baseBars, bars] = seriesOf(option);
    expect(baseBars).toMatchObject({ itemStyle: { color: "transparent" } });
    expect(baseBars?.data).toEqual([0, 70, 0]);
    expect(bars?.data.map((d) => (d as { value: number }).value)).toEqual([100, 30, 70]);
    expect(option.xAxis).toMatchObject({ data: ["start", "cut", "Total"] });
  });

  it("names scatter points and sizes them by a third measure", () => {
    const option = build({
      type: "scatter",
      columns: ["service", "cost", "usage", "users"],
      category_column: "service",
      value_columns: ["cost", "usage", "users"],
      rows: [["EC2", 10, 20, 4]],
    });
    const [points] = seriesOf(option);
    expect(points?.type).toBe("scatter");
    expect(points?.data[0]).toMatchObject({ name: "EC2", value: [10, 20, 4] });
  });

  it("builds sankey nodes and summed links, and needs a group column", () => {
    const flows: ChartInput = {
      ...base,
      type: "sankey",
      columns: ["from", "to", "usd"],
      category_column: "from",
      group_column: "to",
      value_columns: ["usd"],
      rows: [
        ["team", "aws", 5],
        ["team", "aws", 3],
        ["aws", "aws", 1],
      ],
    };
    const [sankey] = seriesOf(build(flows));
    expect(sankey?.data).toEqual([
      { name: "team", itemStyle: { color: "#c1" } },
      { name: "aws", itemStyle: { color: "#c2" } },
    ]);
    expect(sankey?.links).toEqual([{ source: "team", target: "aws", value: 8 }]);
    expect(toEChartsOption({ ...flows, group_column: undefined }, colours)).toBeNull();
  });

  it("honours a fixed series colour without shifting the others", () => {
    const option = build({ options: { colors: { compute: "#fixed" } } });
    const [compute, storage] = seriesOf(option);
    expect(compute?.itemStyle).toEqual({ color: "#fixed" });
    expect(storage?.itemStyle).toEqual({ color: "#c1" });
  });

  it("folds more than eight series into Other, keeping the top seven", () => {
    const option = build({
      group_column: "service",
      columns: ["month", "service", "usd"],
      value_columns: ["usd"],
      rows: longRows(10),
    });
    const names = seriesOf(option).map((s) => s.name);
    expect(names).toHaveLength(8);
    expect(names.at(-1)).toBe("Other");
    expect(names).not.toContain("svc0");
    expect(seriesOf(option).at(-1)?.data[0]).toMatchObject({ value: 60 });
  });

  it("folds pie slices with a custom bucket name", () => {
    const slices = longRows(9).map(([, name, value]) => [name ?? null, value ?? null]);
    const option = build({
      type: "pie",
      columns: ["service", "usd"],
      category_column: "service",
      value_columns: ["usd"],
      rows: slices,
      options: { otherLabel: "Rest" },
    });
    const data = seriesOf(option)[0]?.data as { name: string; value: number }[];
    expect(data).toHaveLength(8);
    expect(data.at(-1)).toMatchObject({ name: "Rest", value: 30 });
  });

  it("returns null for types React draws", () => {
    expect(toEChartsOption({ ...base, type: "table" }, colours)).toBeNull();
    expect(toEChartsOption({ ...base, type: "kpi" }, colours)).toBeNull();
  });
});

describe("annotations", () => {
  const annotations = [{ day: "2026-02-14", text: "Release" }];
  const marks = (option: EChartsOption) =>
    (seriesOf(option)[0]?.markLine as { data: { xAxis?: string }[] } | undefined)?.data ?? [];

  it("draws a note on its month on a time chart", () => {
    const timed = { columns: ["date", "compute"], category_column: "date", annotations };
    const option = build({ ...timed, type: "line", value_columns: ["compute"] });
    expect(marks(option).map((m) => m.xAxis)).toEqual(["2026-02"]);
  });

  it("ignores notes on charts that are not by date", () => {
    expect(marks(build({ annotations }))).toEqual([]);
  });
});

describe("chart locale", () => {
  const axisText = (locale: string) => {
    const yAxis = build({ locale }).yAxis as { axisLabel: { formatter: (v: number) => string } };
    return yAxis.axisLabel.formatter(1234.5);
  };

  it("formats numbers in the app's locale, not the browser's", () => {
    expect(axisText("de-DE")).toBe("1.234,5");
    expect(axisText("en-GB")).toBe("1,234.5");
  });
});
