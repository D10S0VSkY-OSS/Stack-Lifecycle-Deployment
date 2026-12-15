import type { Deployment, Stack } from "@/lib/sld";
import type { ChartInput } from "./chart-input";
import type { Box } from "./nudge";

/** A chart drawn from data the web already has, so the board works without the
 * dashboards API. Each one is seeded at a fixed place of the 12-column grid. */
export type Insight = { id: string; input: ChartInput; box: Box };

type Row = [string, number];

function countBy<T>(items: T[], key: (item: T) => string): Row[] {
  const counts = new Map<string, number>();
  items.forEach((item) => {
    const name = key(item) || "—";
    counts.set(name, (counts.get(name) ?? 0) + 1);
  });
  return [...counts.entries()].sort((a, b) => b[1] - a[1]);
}

function counted(type: ChartInput["type"], title: string, category: string, rows: Row[]) {
  return {
    type,
    title,
    category_column: category,
    value_columns: ["count"],
    columns: [category, "count"],
    rows,
  } satisfies ChartInput;
}

const DAY_MS = 86_400_000;

/** Deployments created on each of the last `days` days (empty days included). */
export function perDay(deploys: Deployment[], days: number, now = Date.now()): Row[] {
  const keys = Array.from({ length: days }, (_, i) =>
    new Date(now - (days - 1 - i) * DAY_MS).toISOString().slice(0, 10),
  );
  const counts = new Map(keys.map((key) => [key, 0]));
  deploys.forEach((d) => {
    const day = d.created_at?.slice(0, 10);
    if (counts.has(day)) counts.set(day, (counts.get(day) ?? 0) + 1);
  });
  return keys.map((key) => [key, counts.get(key) ?? 0]);
}

type Seed = [id: string, x: number, y: number, w: number, h: number];
const PLACES: Seed[] = [
  ["activity", 0, 0, 8, 4],
  ["actions", 8, 0, 4, 4],
  ["environments", 0, 4, 4, 4],
  ["squads", 4, 4, 4, 4],
  ["iac", 8, 4, 4, 4],
];

/** Chart titles in the UI language (the Spanish ones by default). */
export type InsightTitles = { activity: string; actions: string; environments: string; iac: string };

const SPANISH_TITLES: InsightTitles = {
  activity: "Despliegues por día (30 días)",
  actions: "Despliegues por acción",
  environments: "Despliegues por entorno",
  iac: "Stacks por tipo de IaC",
};

/** The default board of the overview: activity, actions, environments, squads, IaC. */
/** `byTermTitle`: the per-project chart's title in the workspace's own word. */
export function defaultInsights(
  deploys: Deployment[],
  stacks: Stack[],
  byTermTitle = "Despliegues por proyecto",
  titles: InsightTitles = SPANISH_TITLES,
): Insight[] {
  const inputs: Record<string, ChartInput> = {
    activity: counted("area", titles.activity, "date", perDay(deploys, 30)),
    actions: counted(
      "pie",
      titles.actions,
      "action",
      countBy(deploys, (d) => d.action),
    ),
    environments: counted(
      "bar",
      titles.environments,
      "environment",
      countBy(deploys, (d) => d.environment),
    ),
    squads: {
      ...counted(
        "bar",
        byTermTitle,
        "squad",
        countBy(deploys, (d) => d.squad),
      ),
      options: { horizontal: true },
    },
    iac: counted(
      "pie",
      titles.iac,
      "iac_type",
      countBy(stacks, (s) => s.iac_type),
    ),
  };
  return PLACES.map(([i, x, y, w, h]) => ({ id: i, input: inputs[i]!, box: { i, x, y, w, h } }));
}
