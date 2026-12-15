/** Series of bar / line / area charts and their reference lines. */
import type { ChartColours, ChartInput, EChartsOption, ReferenceLine } from "../chart-input";
import type { Series, SeriesTable } from "./series-table";
import { formatNumber, haloLabel } from "./shared";

export type CartesianKind = "bar" | "line" | "area";

export interface CartesianContext {
  input: ChartInput;
  colours: ChartColours;
  kind: CartesianKind;
  stacked: boolean;
  percent: boolean;
  horizontal: boolean;
  colourOf: Record<string, string>;
  seriesCount: number;
  categoryCount: number;
}

type Radius = [number, number, number, number];

/** Rounded corners at the value end only: [top-left, top-right, bottom-right, bottom-left]. */
const VALUE_END: Record<"vertical" | "horizontal", Record<"up" | "down", Radius>> = {
  vertical: { up: [4, 4, 0, 0], down: [0, 0, 4, 4] },
  horizontal: { up: [0, 4, 4, 0], down: [4, 0, 0, 4] },
};

function barDatum(ctx: CartesianContext, value: number | null, rounded: boolean) {
  if (!rounded || value === null) return value;
  const orientation = ctx.horizontal ? "horizontal" : "vertical";
  const borderRadius = VALUE_END[orientation][value < 0 ? "down" : "up"];
  return { value, itemStyle: { borderRadius } };
}

function valueLabel(ctx: CartesianContext, stacks: boolean): EChartsOption | undefined {
  if (!ctx.input.options?.show_values) return undefined;
  const outside = ctx.horizontal ? "right" : "top";
  const position = ctx.kind === "bar" && stacks ? "inside" : outside;
  const suffix = ctx.percent ? "%" : "";
  return {
    show: true,
    position,
    ...(stacks ? haloLabel(ctx.colours) : { color: ctx.colours.muted, fontSize: 10 }),
    formatter: (p: { value?: unknown }) => `${formatNumber(p.value, ctx.input.locale)}${suffix}`,
  };
}

function areaStyle(ctx: CartesianContext, colour: string, stacks: boolean) {
  if (ctx.kind !== "area") return undefined;
  return { color: colour, opacity: stacks ? 0.55 : 0.15 };
}

export function seriesOption(ctx: CartesianContext, series: Series, index: number) {
  const colour = ctx.colourOf[series.name] ?? ctx.colours.text;
  const isBar = ctx.kind === "bar";
  const stacks = ctx.stacked && ctx.kind !== "line";
  const rounded = isBar && (!stacks || index === ctx.seriesCount - 1);
  return {
    name: series.name,
    type: isBar ? "bar" : "line",
    stack: stacks ? "total" : undefined,
    symbol: "circle",
    symbolSize: 6,
    showSymbol: !isBar && !stacks && ctx.categoryCount <= 36,
    itemStyle: { color: colour },
    lineStyle: isBar ? undefined : { width: 2, color: colour },
    areaStyle: areaStyle(ctx, colour, stacks),
    barMaxWidth: isBar ? 48 : undefined,
    emphasis: { focus: "series" },
    label: valueLabel(ctx, stacks),
    labelLayout: { hideOverlap: true },
    data: series.values.map((value) => (isBar ? barDatum(ctx, value, rounded) : value)),
  };
}

/** Each category as a share of its total, so stacks reach 100. */
export function toPercent(table: SeriesTable): SeriesTable {
  const totals = table.categories.map((_, i) =>
    table.series.reduce((sum, s) => sum + Math.abs(s.values[i] ?? 0), 0),
  );
  const share = (value: number | null, i: number) => {
    const total = totals[i] ?? 0;
    return value === null || total === 0 ? 0 : Math.round((value / total) * 1000) / 10;
  };
  return {
    categories: table.categories,
    series: table.series.map((s) => ({ ...s, values: s.values.map(share) })),
  };
}

/** Values a reference statistic runs over: category totals when stacked. */
export function plottedValues(table: SeriesTable, stacked: boolean): number[] {
  if (!stacked) {
    return table.series.flatMap((s) => s.values.filter((v): v is number => v !== null));
  }
  return table.categories.map((_, i) =>
    table.series.reduce((sum, s) => sum + (s.values[i] ?? 0), 0),
  );
}

const STATS: Record<NonNullable<ReferenceLine["stat"]>, (sorted: number[]) => number> = {
  min: (sorted) => sorted[0] ?? 0,
  max: (sorted) => sorted[sorted.length - 1] ?? 0,
  average: (sorted) => sorted.reduce((sum, v) => sum + v, 0) / sorted.length,
  median: (sorted) => {
    const mid = Math.floor(sorted.length / 2);
    const upper = sorted[mid] ?? 0;
    return sorted.length % 2 ? upper : ((sorted[mid - 1] ?? 0) + upper) / 2;
  },
};

export interface ResolvedLine {
  label: string;
  value: number;
}

export function resolveLines(lines: ReferenceLine[], values: number[]): ResolvedLine[] {
  const sorted = [...values].sort((a, b) => a - b);
  const valueOf = (line: ReferenceLine): number | null => {
    if (typeof line.value === "number") return line.value;
    return line.stat && sorted.length ? STATS[line.stat](sorted) : null;
  };
  return lines
    .map((line) => ({ label: line.label, value: valueOf(line) }))
    .filter((line): line is ResolvedLine => line.value !== null);
}

export function markLine(lines: ResolvedLine[], ctx: CartesianContext): EChartsOption {
  const axis = ctx.horizontal ? "xAxis" : "yAxis";
  return {
    silent: true,
    symbol: "none",
    lineStyle: { type: "dashed", color: ctx.colours.muted, width: 1 },
    label: {
      color: ctx.colours.text,
      fontSize: 11,
      position: ctx.horizontal ? "start" : "insideEndTop",
    },
    data: lines.map((line) => ({
      name: line.label,
      [axis]: line.value,
      label: { formatter: `${line.label}: ${formatNumber(line.value, ctx.input.locale)}` },
    })),
  };
}
