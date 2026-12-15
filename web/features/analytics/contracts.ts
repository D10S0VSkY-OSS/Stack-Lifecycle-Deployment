import { z } from "zod";

export const CHART_TYPES = [
  "bar",
  "line",
  "area",
  "pie",
  "scatter",
  "table",
  "kpi",
  "matrix",
  "waterfall",
  "treemap",
  "funnel",
  "sankey",
  "map",
] as const;

/** What to draw and from which query; the API checks the query, the web only carries it. */
export const ChartSpecSchema = z.object({
  type: z.enum(CHART_TYPES),
  title: z.string().max(120).default(""),
  query: z.record(z.string(), z.unknown()).default({}),
  options: z.record(z.string(), z.unknown()).default({}),
});
export type ChartSpec = z.output<typeof ChartSpecSchema>;

const LayoutSchema = z.object({ x: z.number(), y: z.number(), w: z.number(), h: z.number() });
export type ChartLayout = z.output<typeof LayoutSchema>;

export const DashboardSchema = z.object({
  id: z.coerce.string(),
  name: z.string(),
  /** `insight` marks the seeded default board every squad sees. */
  kind: z.string().nullable().optional(),
  squad: z.string().default("*"),
  editable: z.boolean().default(false),
  charts: z.array(z.object({ id: z.coerce.string(), spec: ChartSpecSchema, layout: LayoutSchema })),
});
export type Dashboard = z.output<typeof DashboardSchema>;
export type DashboardChart = Dashboard["charts"][number];

const Cell = z.union([z.string(), z.number(), z.null()]);

/** Amounts may arrive as decimal strings; value columns become numbers for the charts. */
export const ChartTableSchema = z
  .object({
    columns: z.array(z.string()),
    rows: z.array(z.array(Cell)),
    category_column: z.string(),
    value_columns: z.array(z.string()),
    group_column: z.string().nullable().optional(),
    currency: z.string().nullable().optional(),
  })
  .transform((table) => {
    const numeric = new Set(table.value_columns.map((name) => table.columns.indexOf(name)));
    const rows = table.rows.map((row) =>
      row.map((cell, index) => (numeric.has(index) && cell !== null ? Number(cell) : cell)),
    );
    return { ...table, rows };
  });
export type ChartTable = z.output<typeof ChartTableSchema>;

/** Deployments the person can see, by region and provider (`/deployment-regions`). */
export const RegionsSchema = z.object({
  items: z.array(
    z.object({
      region: z.string(),
      provider: z.string(),
      deployments: z.number(),
      items: z.array(
        z.object({ id: z.number(), name: z.string(), environment: z.string().nullish() }),
      ),
    }),
  ),
});
export type RegionRow = z.output<typeof RegionsSchema>["items"][number];
