import { pathId, pathKey } from "@/lib/path-id";
import { projectSlugs, slugOf } from "@/features/workspaces/lib/project-slugs";
import { sld, sldAll } from "@/lib/sld";
import type { ListedPolicy, PolicyRun, PolicyTemplateWithParams } from "../types";

/** A governance policy as /api/v2 answers it (`project` is the v1 squad string). */
export interface GovernancePolicyV2 {
  id: string;
  name: string;
  template_key: string;
  params: Record<string, unknown>;
  mode: string;
  provider: string;
  account_id: number | null;
  region: string | null;
  project_id: string | null;
  project: string;
  enabled: boolean;
  last_run?: RunV2 | null;
}

export type RunV2 = Omit<PolicyRun, "id" | "policy_id"> & { id: string; policy_id: string };

/** `squad` is the project's slug (the v1 squad only when unknown). */
export const toPolicy = (p: GovernancePolicyV2, slugs = new Map<string, string>()): ListedPolicy => ({
  id: Number(p.id),
  name: p.name,
  template_key: p.template_key,
  params: p.params,
  mode: p.mode,
  provider: p.provider,
  account_id: p.account_id,
  region: p.region,
  squad: slugOf(slugs, p.project_id, p.project),
  enabled: p.enabled,
  last_run: p.last_run ? toRun(p.last_run) : null,
});

export const toRun = (r: RunV2): PolicyRun => ({ ...r, id: Number(r.id), policy_id: Number(r.policy_id) });

/** The create form's body in v2: the squad field names the project (slug). */
export function policyBody(form: Record<string, unknown> & { squad?: unknown }) {
  const { squad, ...rest } = form;
  return { ...rest, project: String(squad ?? "") };
}

/** Governance policies of workspace `ws` in /api/v2. */
export function governanceApi(ws: string) {
  // Resolved per call: before the workspace loads, building the client must not throw.
  const base = () => `/api/v2/workspaces/${pathKey(ws)}/governance`;
  const one = (id: number) => `${base()}/policies/${pathId(id)}`;
  return {
    templates: () => sld<PolicyTemplateWithParams[]>(`${base()}/templates`),
    list: async () => {
      const [rows, slugs] = await Promise.all([sldAll<GovernancePolicyV2>(`${base()}/policies`), projectSlugs(ws)]);
      return rows.map((row) => toPolicy(row, slugs));
    },
    create: (form: Record<string, unknown>) =>
      sld<GovernancePolicyV2>(`${base()}/policies`, { method: "POST", body: JSON.stringify(policyBody(form)) }),
    change: (id: number, body: Record<string, unknown>) =>
      sld(one(id), { method: "PATCH", body: JSON.stringify(body) }),
    path: one,
    run: (id: number) => sld(`${one(id)}/runs`, { method: "POST" }),
    remove: (id: number) => sld(one(id), { method: "DELETE" }),
    runsPath: (id: number) => `${one(id)}/runs`,
  };
}
