import type { NodeKind, Steps, WorkflowDef, WorkflowRun } from "../types";

/** A run as /api/v2 lists it: `toRun` passes these through, `WorkflowRun` does not name them. */
export type ListedRun = WorkflowRun & { username?: string | null; created_at?: string | null };

export type ListFilters = { query: string; project: string };

/** What the list area shows: nothing yet, a filter with no hits, or the cards. */
export type ListState = "empty" | "noMatches" | "items";

const matchesQuery = (w: WorkflowDef, query: string) =>
  `${w.name} ${w.description ?? ""}`.toLowerCase().includes(query.trim().toLowerCase());

/** Workflows whose name or description contains the query, in the chosen project ("" = all). */
export function filterWorkflows(workflows: WorkflowDef[], { query, project }: ListFilters) {
  return workflows.filter((w) => (!project || w.squad === project) && matchesQuery(w, query));
}

export function listState(total: number, shown: number): ListState {
  if (total === 0) return "empty";
  return shown === 0 ? "noMatches" : "items";
}

/** Projects that own at least one workflow, sorted, for the filter. */
export const workflowProjects = (workflows: WorkflowDef[]) =>
  [...new Set(workflows.map((w) => w.squad))].sort();

const startedAt = (run: ListedRun) => Date.parse(run.created_at ?? "") || 0;

/** Newest first; runs without a date keep the API order behind the dated ones. */
export const recentRuns = (runs: ListedRun[], limit = 8) =>
  [...runs].sort((a, b) => startedAt(b) - startedAt(a) || b.id - a.id).slice(0, limit);

/** The most recent run of each workflow, by workflow id. */
export function lastRuns(runs: ListedRun[]): Map<number, ListedRun> {
  const last = new Map<number, ListedRun>();
  for (const run of recentRuns(runs, runs.length)) {
    if (!last.has(run.workflow_id)) last.set(run.workflow_id, run);
  }
  return last;
}

export const nodeCount = (w: WorkflowDef) => Object.keys(w.definition.environments ?? {}).length;
