import type { ChartSpec } from "../contracts";

type Entry = Pick<ChartSpec, "type"> & { query: Record<string, unknown> };

/** Ready-made widgets; titles come from `analytics.catalogue.<key>` in the reader's language. */
export const CATALOGUE: Record<string, Entry> = {
  deploymentsKpi: { type: "kpi", query: { metric: "deployments", period: "all_time" } },
  failuresKpi: { type: "kpi", query: { metric: "failures", period: "last_30_days" } },
  costKpi: { type: "kpi", query: { metric: "cost", period: "all_time" } },
  byStatus: {
    type: "pie",
    query: { metric: "deployments", dimension: "status", period: "all_time" },
  },
  byProvider: {
    type: "pie",
    query: { metric: "deployments", dimension: "provider", period: "all_time" },
  },
  runsByAction: {
    type: "bar",
    query: { metric: "runs", dimension: "action", period: "last_30_days" },
  },
  runsByEnvironment: {
    type: "bar",
    query: { metric: "runs", dimension: "environment", period: "last_30_days" },
  },
  failuresOverTime: {
    type: "line",
    query: { metric: "failures", grain: "day", period: "last_30_days" },
  },
  durationByWeek: {
    type: "line",
    query: { metric: "apply_duration", grain: "week", period: "last_90_days" },
  },
  costByStack: { type: "bar", query: { metric: "cost", dimension: "stack", period: "all_time" } },
  deploymentsMap: { type: "map", query: { metric: "deployments", period: "all_time" } },
};

export const catalogueSpec = (key: string, title: string): ChartSpec => ({
  ...CATALOGUE[key]!,
  title,
  options: {},
});
