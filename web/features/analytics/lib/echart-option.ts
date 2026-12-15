/** Turns a ChartInput (columns + rows) into an ECharts option object. */
import type { ChartColours, ChartInput, ChartType, EChartsOption } from "./chart-input";
import { areaChart, barChart, lineChart } from "./charts/cartesian";
import { funnelChart } from "./charts/funnel";
import { pieChart } from "./charts/pie";
import { sankeyChart } from "./charts/sankey";
import { scatterChart } from "./charts/scatter";
import type { Builder } from "./charts/shared";
import { treemapChart } from "./charts/treemap";
import { waterfallChart } from "./charts/waterfall";

/** Tables, KPIs and matrices are drawn by React; the map needs its geodata first (map-view). */
const notAChart: Builder = () => null;

const BUILDERS: Record<ChartType, Builder> = {
  bar: barChart,
  line: lineChart,
  area: areaChart,
  pie: pieChart,
  funnel: funnelChart,
  treemap: treemapChart,
  waterfall: waterfallChart,
  scatter: scatterChart,
  sankey: sankeyChart,
  table: notAChart,
  kpi: notAChart,
  matrix: notAChart,
  map: notAChart,
};

/**
 * Inputs come from outside (agent, API): a malformed one degrades to an empty chart,
 * never a crash. The category falls back to the first column, the values to the rest.
 */
export function normalizeInput(raw: ChartInput): ChartInput {
  const columns = raw.columns ?? [];
  const category = columns.includes(raw.category_column) ? raw.category_column : (columns[0] ?? "");
  const groupValid =
    raw.group_column !== undefined &&
    columns.includes(raw.group_column) &&
    raw.group_column !== category;
  const group = groupValid ? raw.group_column : undefined;
  const values = (raw.value_columns ?? []).filter((c) => columns.includes(c) && c !== group);
  return {
    ...raw,
    columns,
    rows: (raw.rows ?? []).filter((row) => Array.isArray(row)),
    category_column: category,
    group_column: group,
    value_columns: values.length ? values : columns.filter((c) => c !== category && c !== group),
  };
}

export function toEChartsOption(input: ChartInput, colours: ChartColours): EChartsOption | null {
  const builder = BUILDERS[input.type] ?? notAChart;
  return builder(normalizeInput(input), colours);
}
