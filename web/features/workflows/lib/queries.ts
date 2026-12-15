import { projectSlugs, slugOf } from "@/features/workspaces/lib/project-slugs";
import { sld, sldAll } from "@/lib/sld";
import type { RunNode, WorkflowDef, WorkflowPayload, WorkflowRun } from "../types";
import { pathId, pathKey } from "@/lib/path-id";

export const WORKFLOWS_KEY = ["workflows"] as const;
export const RUNS_KEY = ["workflow-runs"] as const;
export const runKey = (id: string | number) => ["workflow-run", String(id)] as const;

const json = (method: string, body: unknown): RequestInit => ({ method, body: JSON.stringify(body) });

/** A workflow as /api/v2 answers it (`project` is the v1 squad string). */
interface WorkflowV2 extends Omit<WorkflowDef, "id" | "squad"> {
  id: string;
  project_id?: string | null;
  project: string;
}

type NodeV2 = Omit<RunNode, "deploy_id"> & { deploy_id: string | null; spec: Partial<RunNode> };
interface RunV2 extends Omit<WorkflowRun, "id" | "workflow_id" | "squad" | "nodes"> {
  id: string;
  workflow_id: string;
  project_id?: string | null;
  project: string;
  nodes: NodeV2[];
}

/** `squad` is the project's slug (the v1 squad only when unknown), so edits send it back. */
export const toWorkflow = ({ project, project_id, ...w }: WorkflowV2, slugs = new Map<string, string>()): WorkflowDef => ({
  ...w,
  id: Number(w.id),
  squad: slugOf(slugs, project_id ?? null, project),
});

export const toRun = ({ project, project_id, nodes, ...r }: RunV2, slugs = new Map<string, string>()): WorkflowRun => ({
  ...r,
  id: Number(r.id),
  workflow_id: Number(r.workflow_id),
  squad: slugOf(slugs, project_id ?? null, project),
  nodes: nodes.map(({ spec, ...n }) => ({ ...spec, ...n, deploy_id: n.deploy_id ? Number(n.deploy_id) : null })),
});

/** The editor's payload in v2: the squad field names the project (slug). */
export const toBody = ({ squad, ...p }: WorkflowPayload) => ({ ...p, project: squad });

/** Workflows and their runs in workspace `ws` (/api/v2). */
export function workflowsApi(ws: string) {
  // Resolved per call: before the workspace loads, building the client must not throw.
  const base = () => `/api/v2/workspaces/${pathKey(ws)}`;
  const flow = (id: number) => `${base()}/workflows/${pathId(id)}`;
  const run = (id: number | string) => `${base()}/workflow-runs/${pathId(id)}`;
  const post = async (path: string, body?: unknown) =>
    toRun(await sld<RunV2>(path, { method: "POST", ...(body ? { body: JSON.stringify(body) } : {}) }));
  const node = (runId: number, key: string, segment: string) => post(`${run(runId)}/nodes/${pathKey(key)}/${segment}`);
  return {
    list: async () => {
      const [rows, slugs] = await Promise.all([sldAll<WorkflowV2>(`${base()}/workflows`), projectSlugs(ws)]);
      return rows.map((row) => toWorkflow(row, slugs));
    },
    runs: async () => {
      const [rows, slugs] = await Promise.all([sldAll<RunV2>(`${base()}/workflow-runs`, 200, 200), projectSlugs(ws)]);
      return rows.map((row) => toRun(row, slugs));
    },
    run: async (id: string) => toRun(await sld<RunV2>(run(id))),
    create: async (p: WorkflowPayload) =>
      toWorkflow(await sld<WorkflowV2>(`${base()}/workflows`, json("POST", toBody(p)))),
    update: async (id: number, p: WorkflowPayload) => toWorkflow(await sld<WorkflowV2>(flow(id), json("PUT", toBody(p)))),
    remove: (id: number) => sld(flow(id), { method: "DELETE" }),
    launch: (id: number, action: string) => post(`${flow(id)}/runs`, { variables: {}, action }),
    advance: (runId: number) => post(`${run(runId)}/advances`),
    cancel: (runId: number) => post(`${run(runId)}/cancellation`),
    approve: (runId: number, key: string) => node(runId, key, "approvals"),
    reject: (runId: number, key: string) => node(runId, key, "rejections"),
    retry: (runId: number, key: string) => node(runId, key, "retries"),
  };
}
