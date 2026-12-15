import { getTask } from "@/features/deploy-logs/lib/tasks-v2";
import { pathId, pathKey } from "@/lib/path-id";
import { sld } from "@/lib/sld";
import type { ScopeOutputs, StateResource } from "../types";
import { newIdempotencyKey, type Job } from "./runs-api";
import { generatedConfig } from "./state";

const json = (method: string, body: unknown): RequestInit => ({ method, body: JSON.stringify(body) });
const keyed = (body?: unknown): RequestInit => ({
  method: "POST",
  headers: { "Idempotency-Key": newIdempotencyKey() },
  ...(body === undefined ? {} : { body: JSON.stringify(body) }),
});
const blankless = (value: string | undefined) => value || undefined;

/** The new-deployment form as a v2 body: `squad` names the project (slug), `environment`
 *  is the environment's id; "plan" runs a plan first, "apply" plan and apply. */
export function createBody(mode: "plan" | "apply", form: Record<string, unknown>) {
  const f = form as Record<string, string | undefined> & { variables?: object; tags?: string[] };
  return {
    name: f.name,
    stack: f.stack_name,
    project: f.squad,
    environment: f.environment,
    branch: blankless(f.stack_branch),
    project_path: blankless(f.project_path),
    tfvar_file: blankless(f.tfvar_file),
    tf_version: blankless(f.tf_version),
    tags: f.tags,
    variables: f.variables ?? {},
    source_deployment_id: form.source_deploy_id,
    plan_only: mode === "plan",
  };
}

/** The edit form as a v2 PATCH body (DeploymentUpdate). */
export function updateBody(form: Record<string, unknown>) {
  const f = form as Record<string, string | undefined> & { variables?: object; tags?: string[] };
  return {
    branch: blankless(f.stack_branch),
    project_path: blankless(f.project_path),
    tfvar_file: blankless(f.tfvar_file),
    tf_version: blankless(f.tf_version),
    tags: f.tags,
    variables: f.variables,
    webhook_url: blankless(f.webhook_url),
  };
}

interface ScopeRowV2 {
  deployment_id: string;
  name: string;
  stack: string;
  outputs: Record<string, unknown>;
}

/** Every deployment endpoint of workspace `ws` (/api/v2) beyond list, detail and runs. */
export function deployApi(ws: string) {
  // Resolved per call: before the workspace loads, building the client must not throw.
  const base = () => `/api/v2/workspaces/${pathKey(ws)}`;
  const one = (id: string) => `${base()}/deployments/${pathId(id)}`;
  return {
    create: (mode: "plan" | "apply", form: Record<string, unknown>) =>
      sld(`${base()}/deployments`, json("POST", createBody(mode, form))),
    /** Saves the definition, then queues a plan, or an apply, with it. */
    update: async (mode: "plan" | "apply", id: string, form: Record<string, unknown>) => {
      await sld(one(id), json("PATCH", updateBody(form)));
      return sld<Job>(`${one(id)}/${mode === "plan" ? "plans" : "applies"}`, keyed());
    },
    /** As v1's delete: tear the infrastructure down, then forget the record. */
    remove: async (id: string) => {
      await sld<Job>(`${one(id)}/destroys`, keyed());
      return sld(one(id), { method: "DELETE" });
    },
    /** Forgets the record only; the infrastructure stays (v1's force delete). */
    forceRemove: (id: string) => sld(one(id), { method: "DELETE" }),
    lock: (id: string) => sld(`${one(id)}/lock`, { method: "PUT" }),
    unlock: (id: string) => sld(`${one(id)}/lock`, { method: "DELETE" }),
    /** Drops a stuck task's stored result (Flask "unlock task"). */
    dropTask: (taskId: string) => sld(`${base()}/tasks/${pathKey(taskId)}`, { method: "DELETE" }),
    /** Outputs, sensitive values masked by the API. */
    outputs: async (id: string) => (await sld<{ outputs: Record<string, unknown> }>(`${one(id)}/outputs`)).outputs,
    /** Managed resources of the state, as the API summarises them (no attributes). */
    resources: async (id: string) => (await sld<{ resources: StateResource[] }>(`${one(id)}/state`)).resources,
    generated: async (taskId: string) => generatedConfig(await getTask(ws, taskId)),
    scopeOutputs: async (project: string, environment: string): Promise<ScopeOutputs[]> => {
      const query = new URLSearchParams({ project, ...(environment ? { environment } : {}) });
      const rows = await sld<ScopeRowV2[]>(`${base()}/deployment-outputs?${query.toString()}`);
      return rows.map((r) => ({
        deploy_id: Number(r.deployment_id),
        deploy_name: r.name,
        stack_name: r.stack,
        outputs: r.outputs,
      }));
    },
  };
}
