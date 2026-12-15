/** Helpers shared by every chart builder: data access, folding, formatting, chrome. */
import { seriesColors } from "@sld/ui/chart-palettes";

import type { Cell, ChartColours, ChartInput, EChartsOption } from "../chart-input";

export type Builder = (input: ChartInput, colours: ChartColours) => EChartsOption | null;

/** Categorical slots: past this, the smallest series fold into one bucket. */
export const MAX_SERIES = 8;

/** One formatter per locale tag ("" is the runtime default): they are costly to build. */
const numberFormats = new Map<string, Intl.NumberFormat>();

function numberFormat(locale: string | undefined): Intl.NumberFormat {
  const key = locale ?? "";
  const cached = numberFormats.get(key);
  if (cached) return cached;
  const created = new Intl.NumberFormat(locale, { maximumFractionDigits: 2 });
  numberFormats.set(key, created);
  return created;
}

export function num(value: unknown): number | null {
  if (value === null || value === undefined || value === "") return null;
  if (typeof value === "boolean") return null;
  const parsed = typeof value === "number" ? value : Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

export function labelOf(value: unknown): string {
  return value === null || value === undefined || value === "" ? "—" : String(value);
}

/** `locale` is the chart's `ChartInput.locale`, so numbers follow the app, not the browser. */
export function formatNumber(value: unknown, locale?: string): string {
  const parsed = num(value);
  return parsed === null ? "—" : numberFormat(locale).format(parsed);
}

const HTML_ESCAPES: Record<string, string> = {
  "&": "&amp;",
  "<": "&lt;",
  ">": "&gt;",
  '"': "&quot;",
  "'": "&#39;",
};

/** Tooltip formatters return HTML: data-provided names must not inject markup. */
export function escapeHtml(text: string): string {
  return text.replace(/[&<>"']/g, (char) => HTML_ESCAPES[char] ?? char);
}

export function tipLine(marker: string | undefined, name: string, value: string): string {
  return `${marker ?? ""}${escapeHtml(name)}: <b>${escapeHtml(value)}</b>`;
}

/** Values of a column, or an empty list when the column is missing. */
export function column(input: ChartInput, name: string | undefined): Cell[] {
  const index = name === undefined ? -1 : input.columns.indexOf(name);
  return index < 0 ? [] : input.rows.map((row) => row[index] ?? null);
}

export function otherLabel(input: ChartInput): string {
  return input.options?.otherLabel ?? "Other";
}

/**
 * Names that keep their own slot: all of them up to MAX_SERIES, otherwise the top
 * MAX_SERIES - 1 by absolute total (the rest fold into the "Other" bucket).
 */
export function keptNames(totals: Map<string, number>): Set<string> {
  if (totals.size <= MAX_SERIES) return new Set(totals.keys());
  const ranked = [...totals.entries()].sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]));
  return new Set(ranked.slice(0, MAX_SERIES - 1).map(([name]) => name));
}

export interface Slice {
  name: string;
  value: number;
}

/** Sums repeated names, then folds the smallest slices into the "Other" bucket. */
export function foldSlices(slices: Slice[], other: string): Slice[] {
  const totals = new Map<string, number>();
  slices.forEach(({ name, value }) => totals.set(name, (totals.get(name) ?? 0) + value));
  const kept = keptNames(totals);
  const entries = [...totals.entries()];
  const result = entries
    .filter(([name]) => kept.has(name))
    .map(([name, value]) => ({ name, value }));
  if (result.length === entries.length) return result;
  const rest = entries
    .filter(([name]) => !kept.has(name))
    .reduce((sum, [, value]) => sum + value, 0);
  return [...result, { name: other, value: rest }];
}

/** Colour per name: fixed choices win, the rest take palette slots in order. */
export function coloursFor(
  names: string[],
  input: ChartInput,
  colours: ChartColours,
): Record<string, string> {
  return seriesColors(names, colours.palette, input.options?.colors ?? {});
}

/** Slices of a one-dimension chart: category column × first value column. */
export function slicesOf(input: ChartInput): Slice[] {
  const values = column(input, input.value_columns[0]);
  return column(input, input.category_column).map((category, i) => ({
    name: labelOf(category),
    value: num(values[i]) ?? 0,
  }));
}

export function tooltipStyle(colours: ChartColours): EChartsOption {
  return {
    backgroundColor: colours.surface,
    borderColor: colours.grid,
    borderWidth: 1,
    textStyle: { color: colours.text, fontSize: 12 },
  };
}

export function legendFor(count: number, colours: ChartColours): EChartsOption | undefined {
  if (count < 2) return undefined;
  return {
    top: 0,
    left: "center",
    type: "scroll",
    icon: "circle",
    textStyle: { color: colours.muted },
  };
}

export function axisLabel(colours: ChartColours): EChartsOption {
  return { color: colours.muted, fontSize: 11 };
}

/** Hairline grid, no axis line: the data carries the weight. */
export function valueAxis(
  colours: ChartColours,
  locale: string | undefined,
  extra: EChartsOption = {},
): EChartsOption {
  return {
    type: "value",
    axisLabel: { ...axisLabel(colours), formatter: (v: number) => formatNumber(v, locale) },
    axisLine: { show: false },
    splitLine: { lineStyle: { color: colours.grid, width: 1 } },
    ...extra,
  };
}

/** Text over a coloured mark: theme text with a surface halo, never the series colour. */
export function haloLabel(colours: ChartColours): EChartsOption {
  return {
    color: colours.text,
    textBorderColor: colours.surface,
    textBorderWidth: 2,
    fontSize: 11,
  };
}

/** Round down to two significant digits (axis start): 257.3 M → 250 M. */
export function niceFloor(value: number): number {
  if (value <= 0) return 0;
  const step = Math.pow(10, Math.floor(Math.log10(value)) - 1);
  return Math.floor(value / step) * step;
}
