import { pathId, pathKey } from "@/lib/path-id";
import { sld, sldAll, type Deployment, type PolicyDecision } from "@/lib/sld";
import { projectSlugs, slugOf } from "@/features/workspaces/lib/project-slugs";
import type { DeploymentExtras } from "../types";

/** A deployment as /api/v2 answers it (DeploymentOut); variables come apart, masked. */
export interface DeploymentV2 {
  id: string;
  name: string;
  stack: string;
  project_id: string | null;
  environment_id: string | null;
  project: string;
  environment: string | null;
  action: string | null;
  task_id: string | null;
  branch: string | null;
  tags: string[] | null;
  tf_version: string | null;
  project_path: string | null;
  tfvar_file: string | null;
  protected: boolean;
  requires_approval: boolean;
  approved: boolean;
  approved_by: string | null;
  drift: boolean | null;
  cost: Deployment["cost"];
  policy_decision: PolicyDecision | null;
  power_status?: Deployment["power_status"];
  cloud?: string;
  engine?: string;
  username: string;
  created_at: string | null;
  updated_at: string | null;
}

/** The v2 answer in the shape the board and the detail already read; `squad` is the
 *  project's slug (its v1 squad only when the slug is unknown). */
export function toDeployment(
  row: DeploymentV2,
  variables: Record<string, unknown> = {},
  slugs: Map<string, string> = new Map(),
) {
  return {
    id: Number(row.id),
    name: row.name,
    action: row.action ?? "",
    stack_name: row.stack,
    stack_branch: row.branch ?? "",
    environment: row.environment ?? "",
    squad: slugOf(slugs, row.project_id, row.project),
    project_id: row.project_id,
    environment_id: row.environment_id,
    username: row.username,
    task_id: row.task_id ?? "",
    created_at: row.created_at ?? "",
    updated_at: row.updated_at,
    project_path: row.project_path ?? "",
    tfvar_file: row.tfvar_file,
    variables,
    protected: row.protected,
    requires_approval: row.requires_approval,
    approved: row.approved,
    approved_by: row.approved_by,
    cost: row.cost,
    drift: row.drift,
    policy_decision: row.policy_decision,
    power_status: row.power_status ?? null,
    cloud: row.cloud ?? "other",
    engine: row.engine ?? "terraform",
    tags: row.tags,
    tf_version: row.tf_version,
  } satisfies Deployment & DeploymentExtras;
}

/** A deployment as a CSV export row: the board's `squad` key goes out as `project`, in place. */
export function toCsvRow(deployment: object): Record<string, unknown> {
  return Object.fromEntries(
    Object.entries(deployment).map(([key, value]) => [key === "squad" ? "project" : key, value]),
  );
}

const base = (ws: string) => `/api/v2/workspaces/${pathKey(ws)}/deployments`;

/** Every deployment of workspace `ws`, newest first. */
export async function listDeployments(ws: string, filters: Record<string, string> = {}): Promise<Deployment[]> {
  const query = new URLSearchParams(filters).toString();
  const url = query ? `${base(ws)}?${query}` : base(ws);
  const [rows, slugs] = await Promise.all([sldAll<DeploymentV2>(url), projectSlugs(ws)]);
  return rows.map((row) => toDeployment(row, {}, slugs));
}

/** One deployment with its (masked) variables. */
export async function getDeployment(ws: string, id: string | number) {
  const one = `${base(ws)}/${pathId(String(id))}`;
  const [row, vars, slugs] = await Promise.all([
    sld<DeploymentV2>(one),
    sld<{ variables: Record<string, unknown> }>(`${one}/variables`),
    projectSlugs(ws),
  ]);
  return toDeployment(row, vars.variables, slugs);
}
