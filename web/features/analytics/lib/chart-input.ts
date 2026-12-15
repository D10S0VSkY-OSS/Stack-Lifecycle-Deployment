/** What a chart draws: a result table plus how to read it. */
import type { PaletteName } from "@sld/ui/chart-palettes";

export type ChartType =
  | "bar"
  | "line"
  | "area"
  | "pie"
  | "scatter"
  | "table"
  | "kpi"
  | "matrix"
  | "waterfall"
  | "treemap"
  | "funnel"
  | "sankey"
  | "map";

export type Cell = string | number | null;

export interface ReferenceLine {
  label: string;
  stat?: "average" | "median" | "min" | "max";
  value?: number;
}

export type SortMode = "value_desc" | "value_asc" | "category";

export interface ChartOptions {
  stacked?: boolean;
  stack_mode?: "normal" | "percent";
  /** Bars only: categories on the Y axis, values on the X axis. */
  horizontal?: boolean;
  show_values?: boolean;
  reference_lines?: ReferenceLine[];
  /** Pie: false draws a full pie (donut by default). */
  donut?: boolean;
  /** Waterfall: categories that are absolute totals (the rest are changes). */
  total_categories?: string[];
  palette?: PaletteName;
  /** The chart's own colour (hex or theme token): its first series, or its first slice. */
  color?: string;
  /** Fixed colour per series name; wins over the palette. */
  colors?: Record<string, string>;
  sort?: SortMode;
  /** Name of the bucket that folds the smallest series (default "Other"). */
  otherLabel?: string;
  /** Name of the closing waterfall bar when the data has none (default "Total"). */
  totalLabel?: string;
}

/** A dated note of the workspace (`day` is `YYYY-MM-DD`). */
export interface ChartAnnotation {
  day: string;
  text: string;
}

export interface ChartInput {
  type: ChartType;
  title: string;
  category_column: string;
  /** Second dimension (long format): series, point colour, treemap parent, sankey target. */
  group_column?: string;
  value_columns: string[];
  columns: string[];
  rows: Cell[][];
  /** Currency of the amounts when the API says it (`multi_currency`); USD otherwise. */
  currency?: string;
  /** BCP 47 tag of the app's resolved locale (numbers, sorting); runtime default if absent. */
  locale?: string;
  options?: ChartOptions;
  /** Drawn on time charts only (category column `date`). */
  annotations?: ChartAnnotation[];
}

/** Theme colours resolved by the caller, so the builders stay pure. */
export interface ChartColours {
  palette: string[];
  text: string;
  muted: string;
  grid: string;
  surface: string;
}

export type EChartsOption = Record<string, unknown>;
