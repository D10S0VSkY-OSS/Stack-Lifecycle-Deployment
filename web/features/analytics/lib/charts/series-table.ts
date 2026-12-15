/**
 * Turns a result table into categories × series, from either shape:
 * wide (one value column per series) or long (category × group × first value).
 * Series beyond MAX_SERIES fold into the "Other" bucket; series keep the order in
 * which they first appear, so their colour does not depend on the ranking.
 */
import type { ChartInput, SortMode } from "../chart-input";
import { column, keptNames, labelOf, num, otherLabel } from "./shared";

export interface Series {
  name: string;
  values: (number | null)[];
}

export interface SeriesTable {
  categories: string[];
  series: Series[];
}

type Cells = Map<string, Map<string, number | null>>;

function addCell(cells: Cells, category: string, name: string, value: number | null): void {
  const row = cells.get(category) ?? new Map<string, number | null>();
  const previous = row.get(name) ?? null;
  row.set(name, value === null ? previous : (previous ?? 0) + value);
  cells.set(category, row);
}

function wideCells(input: ChartInput): [string[], Cells] {
  const categories = column(input, input.category_column).map(labelOf);
  const cells: Cells = new Map();
  input.value_columns.forEach((name) => {
    const values = column(input, name);
    categories.forEach((category, i) => addCell(cells, category, name, num(values[i])));
  });
  return [input.value_columns, cells];
}

function longCells(input: ChartInput, group: string): [string[], Cells] {
  const categories = column(input, input.category_column).map(labelOf);
  const groups = column(input, group).map(labelOf);
  const values = column(input, input.value_columns[0]);
  const cells: Cells = new Map();
  categories.forEach((category, i) => {
    addCell(cells, category, groups[i] ?? "—", num(values[i]));
  });
  return [[...new Set(groups)], cells];
}

function totalsOf(names: string[], cells: Cells): Map<string, number> {
  const totals = new Map<string, number>(names.map((name) => [name, 0]));
  cells.forEach((row) => {
    row.forEach((value, name) => totals.set(name, (totals.get(name) ?? 0) + Math.abs(value ?? 0)));
  });
  return totals;
}

function foldedValue(row: Map<string, number | null>, folded: string[]): number | null {
  const present = folded.map((name) => row.get(name) ?? null).filter((v) => v !== null);
  return present.length ? present.reduce((sum, v) => sum + v, 0) : null;
}

function buildTable(input: ChartInput, names: string[], cells: Cells): SeriesTable {
  const categories = [...cells.keys()];
  const kept = keptNames(totalsOf(names, cells));
  const shown = names.filter((name) => kept.has(name));
  const folded = names.filter((name) => !kept.has(name));
  const series = shown.map((name) => ({
    name,
    values: categories.map((category) => cells.get(category)?.get(name) ?? null),
  }));
  if (folded.length === 0) return { categories, series };
  const other = {
    name: otherLabel(input),
    values: categories.map((category) => foldedValue(cells.get(category) ?? new Map(), folded)),
  };
  return { categories, series: [...series, other] };
}

function categoryTotal(table: SeriesTable, index: number): number {
  return table.series.reduce((sum, s) => sum + (s.values[index] ?? 0), 0);
}

type Compare = (table: SeriesTable, locale?: string) => (a: number, b: number) => number;

const COMPARE: Record<SortMode, Compare> = {
  value_desc: (table) => (a, b) => categoryTotal(table, b) - categoryTotal(table, a),
  value_asc: (table) => (a, b) => categoryTotal(table, a) - categoryTotal(table, b),
  category: (table, locale) => (a, b) =>
    (table.categories[a] ?? "").localeCompare(table.categories[b] ?? "", locale, {
      numeric: true,
    }),
};

/** Reorders the categories (and every series with them) without mutating the table. */
export function sortTable(
  table: SeriesTable,
  mode: SortMode | undefined,
  locale?: string,
): SeriesTable {
  if (!mode) return table;
  const order = table.categories.map((_, i) => i).sort(COMPARE[mode](table, locale));
  return {
    categories: order.map((i) => table.categories[i] ?? ""),
    series: table.series.map((s) => ({ ...s, values: order.map((i) => s.values[i] ?? null) })),
  };
}

export function seriesTable(input: ChartInput): SeriesTable {
  const group = input.group_column;
  const [names, cells] = group ? longCells(input, group) : wideCells(input);
  return sortTable(buildTable(input, names, cells), input.options?.sort, input.locale);
}
