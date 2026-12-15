import type { ChartSpec } from "../contracts";

/** The API's chart rules (src/dashboards/domain/charts.py), so forms only offer what it takes. */
export const TYPES = ["bar", "line", "area", "pie", "table", "kpi", "map"] as const;
export const METRICS = ["deployments", "runs", "failures", "apply_duration", "cost"] as const;
export const GRAINS = ["day", "week", "month"] as const;
export const PERIODS = [
  "last_7_days",
  "last_30_days",
  "last_90_days",
  "year_to_date",
  "all_time",
] as const;

const COMMON = ["squad", "environment", "stack", "provider", "engine"];
export const DIMENSIONS: Record<string, string[]> = {
  deployments: [...COMMON, "status", "drift"],
  runs: [...COMMON, "status", "action"],
  failures: [...COMMON, "action"],
  apply_duration: [...COMMON, "action"],
  cost: COMMON,
};

/** Per type: does it need (true), refuse (false) or accept (null) a dimension / a grain. */
const SHAPES: Record<string, [boolean | null, boolean | null]> = {
  kpi: [false, false],
  map: [false, false],
  pie: [true, false],
  line: [null, true],
  area: [null, true],
  bar: [null, null],
  table: [null, null],
};

type Query = { metric?: string; dimension?: string | null; grain?: string | null };

/** The draft bent to its type's shape: a dimension or grain dropped or filled in. */
export function fitShape(spec: ChartSpec): ChartSpec {
  const query = spec.query as Query;
  // The map counts deployments by region; no other metric.
  const metric = spec.type === "map" ? "deployments" : (query.metric ?? "deployments");
  const allowed = DIMENSIONS[metric] ?? COMMON;
  const [needsDimension, needsGrain] = SHAPES[spec.type] ?? [null, null];
  const known = query.dimension && allowed.includes(query.dimension) ? query.dimension : null;
  const dimension =
    needsDimension === false ? null : (known ?? (needsDimension ? allowed[0] : null));
  const timed = needsGrain === true && metric !== "cost";
  const grain =
    needsGrain === false || metric === "cost" ? null : (query.grain ?? (timed ? "week" : null));
  return { ...spec, query: { ...spec.query, metric, dimension, grain } };
}
