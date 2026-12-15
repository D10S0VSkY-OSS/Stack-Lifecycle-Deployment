/** Bar, line and area charts on one value axis (no secondary axis, by design). */
import type { ChartColours, ChartInput, EChartsOption } from "../chart-input";
import {
  markLine,
  plottedValues,
  resolveLines,
  seriesOption,
  toPercent,
  type CartesianContext,
  type CartesianKind,
  type ResolvedLine,
} from "./cartesian-series";
import { annotationLines, TIME_COLUMN } from "./annotation-marks";
import { seriesTable } from "./series-table";
import {
  axisLabel,
  coloursFor,
  escapeHtml,
  formatNumber,
  legendFor,
  tipLine,
  tooltipStyle,
  valueAxis,
  type Builder,
} from "./shared";

interface TipParam {
  axisValueLabel?: string;
  name?: string;
  marker?: string;
  seriesName?: string;
  value?: unknown;
}

function tooltip(ctx: CartesianContext): EChartsOption {
  const suffix = ctx.percent ? "%" : "";
  const crosshair = {
    type: "cross",
    label: { show: false },
    lineStyle: { color: ctx.colours.muted },
    crossStyle: { color: ctx.colours.muted },
  };
  const axisTrigger = ctx.kind !== "bar";
  return {
    trigger: axisTrigger ? "axis" : "item",
    axisPointer: axisTrigger ? crosshair : undefined,
    formatter: (params: TipParam | TipParam[]) => {
      const list = Array.isArray(params) ? params : [params];
      const head = list[0]?.axisValueLabel ?? list[0]?.name ?? "";
      const value = (p: TipParam) => formatNumber(datumValue(p.value), ctx.input.locale);
      const lines = list.map((p) => tipLine(p.marker, p.seriesName ?? "", `${value(p)}${suffix}`));
      return [`<b>${escapeHtml(head)}</b>`, ...lines].join("<br/>");
    },
    ...tooltipStyle(ctx.colours),
  };
}

function datumValue(value: unknown): unknown {
  if (value && typeof value === "object" && "value" in value) return value.value;
  return value;
}

function categoryAxis(ctx: CartesianContext, categories: string[]): EChartsOption {
  const rotate = !ctx.horizontal && categories.length > 6 ? 30 : 0;
  return {
    type: "category",
    data: categories,
    axisLabel: {
      ...axisLabel(ctx.colours),
      // Auto interval measures labels before truncation and skips long ones (an Azure
      // subscription id); show every label and let hideOverlap drop real collisions.
      interval: 0,
      hideOverlap: true,
      rotate,
      width: ctx.horizontal ? 150 : 110,
      overflow: "truncate",
    },
    axisLine: { lineStyle: { color: ctx.colours.grid } },
    axisTick: { show: false },
    boundaryGap: ctx.kind === "bar",
    // Horizontal ranking: first row on top.
    inverse: ctx.horizontal,
  };
}

/** markLine does not stretch the axis: make room for a line beyond the data. */
function axisExtent(lines: ResolvedLine[], values: number[]): EChartsOption {
  if (lines.length === 0) return {};
  const refs = lines.map((line) => line.value);
  const above = Math.max(...refs) > Math.max(0, ...values);
  const below = Math.min(...refs) < Math.min(0, ...values);
  return {
    max: above ? Math.max(...refs) * 1.08 : undefined,
    min: below ? Math.min(...refs) * 1.08 : undefined,
  };
}

function contextOf(input: ChartInput, colours: ChartColours, kind: CartesianKind) {
  const options = input.options ?? {};
  const percent = options.stack_mode === "percent" && kind !== "line";
  const raw = seriesTable(input);
  const table = percent ? toPercent(raw) : raw;
  const names = table.series.map((s) => s.name);
  const ctx: CartesianContext = {
    input,
    colours,
    kind,
    stacked: (options.stacked ?? false) || percent,
    percent,
    horizontal: (options.horizontal ?? false) && kind === "bar",
    colourOf: coloursFor(names, input, colours),
    seriesCount: names.length,
    categoryCount: table.categories.length,
  };
  return { ctx, table };
}

function cartesianOption(input: ChartInput, colours: ChartColours, kind: CartesianKind) {
  const { ctx, table } = contextOf(input, colours, kind);
  const series = table.series.map((s, i) => seriesOption(ctx, s, i));
  const values = plottedValues(table, ctx.stacked);
  const lines = ctx.percent ? [] : resolveLines(input.options?.reference_lines ?? [], values);
  const timed = !ctx.horizontal && input.category_column === TIME_COLUMN;
  const notes = timed ? annotationLines(table.categories, input.annotations ?? [], colours) : [];
  const marks = markLine(lines, ctx);
  const first = series[0];
  if (first && lines.length + notes.length) {
    Object.assign(first, { markLine: { ...marks, data: [...(marks.data as object[]), ...notes] } });
  }
  const suffix = ctx.percent ? "%" : "";
  const valuesAxis = valueAxis(colours, input.locale, {
    ...axisExtent(lines, values),
    ...(ctx.percent ? { max: 100 } : {}),
    axisLabel: {
      ...axisLabel(colours),
      formatter: (v: number) => `${formatNumber(v, input.locale)}${suffix}`,
    },
  });
  const categories = categoryAxis(ctx, table.categories);
  const legend = legendFor(series.length, colours);
  return {
    tooltip: tooltip(ctx),
    legend,
    grid: {
      left: 16,
      right: lines.length ? 40 : 24,
      top: legend ? 40 : 24,
      bottom: 16,
      outerBoundsMode: "same",
      outerBoundsContain: "axisLabel",
    },
    xAxis: ctx.horizontal ? valuesAxis : categories,
    yAxis: ctx.horizontal ? categories : valuesAxis,
    series,
  };
}

export const barChart: Builder = (input, colours) => cartesianOption(input, colours, "bar");
export const lineChart: Builder = (input, colours) => cartesianOption(input, colours, "line");
export const areaChart: Builder = (input, colours) => cartesianOption(input, colours, "area");
