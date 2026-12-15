/** Waterfall (bridge): totals from zero, changes floating on the running total. */
import type { Cell, ChartColours, ChartInput, EChartsOption } from "../chart-input";
import {
  axisLabel,
  column,
  coloursFor,
  escapeHtml,
  formatNumber,
  labelOf,
  niceFloor,
  num,
  tooltipStyle,
  valueAxis,
  type Builder,
} from "./shared";

export interface WaterfallStep {
  name: string;
  /** For a total: the total; for a change: the change (+/−). */
  value: number;
  isTotal: boolean;
  low: number;
  high: number;
  /** Running total after this step. */
  running: number;
}

/** Colour keys, overridable through `options.colors`. */
export const WATERFALL_KEYS = ["total", "increase", "decrease"] as const;

/** With exactly a start and an end total, put them at the ends whatever the row order. */
function orderedRows(input: ChartInput, totals: string[]): Cell[][] {
  const index = input.columns.indexOf(input.category_column);
  const nameOf = (row: Cell[]) => labelOf(row[index]);
  const [start, end] = totals;
  if (totals.length !== 2 || start === end) return input.rows;
  const first = input.rows.filter((row) => nameOf(row) === start);
  const last = input.rows.filter((row) => nameOf(row) === end);
  if (first.length !== 1 || last.length !== 1) return input.rows;
  const middle = input.rows.filter((row) => !totals.includes(nameOf(row)));
  return [...first, ...middle, ...last];
}

function step(name: string, value: number, isTotal: boolean, from: number): WaterfallStep {
  const running = isTotal ? value : from + value;
  const base = isTotal ? 0 : from;
  return {
    name,
    value,
    isTotal,
    low: Math.min(base, running),
    high: Math.max(base, running),
    running,
  };
}

/** Steps of the bridge; without an explicit closing total one is appended. */
export function waterfallSteps(input: ChartInput): WaterfallStep[] {
  const totals = (input.options?.total_categories ?? []).map(String);
  const rows = orderedRows(input, totals);
  const ordered = { ...input, rows };
  const values = column(ordered, input.value_columns[0]);
  const steps: WaterfallStep[] = [];
  column(ordered, input.category_column).forEach((category, i) => {
    const name = labelOf(category);
    const from = steps[steps.length - 1]?.running ?? 0;
    steps.push(step(name, num(values[i]) ?? 0, totals.includes(name), from));
  });
  const last = steps[steps.length - 1];
  if (last && !last.isTotal) {
    steps.push(step(input.options?.totalLabel ?? "Total", last.running, true, 0));
  }
  return steps;
}

/** Large positive bridges start just below their lowest point, not at zero. */
function axisMin(steps: WaterfallStep[]): number | undefined {
  const low = Math.min(...steps.map((s) => (s.isTotal ? s.value : s.low)));
  const high = Math.max(...steps.map((s) => s.high));
  const zoom = steps.length > 0 && low > 0 && low > high * 0.3 && steps.some((s) => !s.isTotal);
  return zoom ? niceFloor(low - (high - low) * 0.35) : undefined;
}

function colourKey(s: WaterfallStep): (typeof WATERFALL_KEYS)[number] {
  if (s.isTotal) return "total";
  return s.value >= 0 ? "increase" : "decrease";
}

function signed(s: WaterfallStep, locale: string | undefined): string {
  return `${!s.isTotal && s.value > 0 ? "+" : ""}${formatNumber(s.value, locale)}`;
}

function tooltip(steps: WaterfallStep[], colours: ChartColours, locale?: string): EChartsOption {
  return {
    trigger: "item",
    formatter: (p: { dataIndex?: number }) => {
      const s = steps[p.dataIndex ?? 0];
      if (!s) return "";
      const running = s.isTotal ? "" : ` → ${formatNumber(s.running, locale)}`;
      return `<b>${escapeHtml(s.name)}</b><br/><b>${signed(s, locale)}</b>${running}`;
    },
    ...tooltipStyle(colours),
  };
}

export const waterfallChart: Builder = (input, colours) => {
  const steps = waterfallSteps(input);
  const colourOf = coloursFor([...WATERFALL_KEYS], input, colours);
  const names = steps.map((s) => s.name);
  return {
    tooltip: tooltip(steps, colours, input.locale),
    grid: { left: 16, right: 24, top: 28, bottom: 16, outerBoundsMode: "same" },
    xAxis: {
      type: "category",
      data: names,
      axisLabel: { ...axisLabel(colours), hideOverlap: true, rotate: names.length > 6 ? 30 : 0 },
      axisLine: { lineStyle: { color: colours.grid } },
      axisTick: { show: false },
    },
    yAxis: valueAxis(colours, input.locale, { min: axisMin(steps) }),
    series: [
      {
        // Invisible base from zero to the bottom of each floating bar.
        type: "bar",
        stack: "waterfall",
        stackStrategy: "all",
        itemStyle: { color: "transparent" },
        emphasis: { disabled: true },
        tooltip: { show: false },
        data: steps.map((s) => s.low),
      },
      {
        type: "bar",
        stack: "waterfall",
        stackStrategy: "all",
        barMaxWidth: 56,
        data: steps.map((s) => ({
          value: s.high - s.low,
          itemStyle: { color: colourOf[colourKey(s)], borderRadius: 4 },
        })),
        label: {
          show: true,
          position: "top",
          fontSize: 10,
          color: colours.muted,
          formatter: (p: { dataIndex?: number }) => {
            const s = steps[p.dataIndex ?? 0];
            return s ? signed(s, input.locale) : "";
          },
        },
        labelLayout: { hideOverlap: true },
      },
    ],
  };
};
