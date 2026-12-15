import { pathId, pathKey } from "@/lib/path-id";
import { sld } from "@/lib/sld";

/** Runs of a deployment in /api/v2, each one a sub-resource that queues a job. */
export type RunSegment = "plans" | "applies" | "destroys" | "drifts" | "power-offs" | "power-ons";

/** GET …/power-plan: what powering off or on would touch, from the stored state. */
export interface PowerPlan {
  deployment_id: string;
  power_status: string | null;
  resources: { address: string; type: string; id: string; effect: "stop" | "scale_to_zero" | "unsupported" }[];
}

export interface Job {
  deployment_id: string;
  action: string;
  task_id: string;
  status: string;
}

/** One per user intent: a retry of the same request sends the same key and queues nothing new. */
export const newIdempotencyKey = () => `web-${crypto.randomUUID()}`;

const keyed = (key: string, body?: unknown): RequestInit => ({
  method: "POST",
  headers: { "Idempotency-Key": key },
  ...(body === undefined ? {} : { body: JSON.stringify(body) }),
});

const put = (body: unknown): RequestInit => ({ method: "PUT", body: JSON.stringify(body) });

/** Deployment actions in workspace `ws`; `key` defaults to a new one per call (per click). */
export function deployRuns(ws: string) {
  const one = (id: string) => `/api/v2/workspaces/${pathKey(ws)}/deployments/${pathId(id)}`;
  return {
    run: (id: string, segment: RunSegment, key = newIdempotencyKey()) =>
      sld<Job>(`${one(id)}/${segment}`, keyed(key)),
    approve: (id: string, approve: boolean, key = newIdempotencyKey()) =>
      sld(`${one(id)}/approvals`, keyed(key, { approve })),
    powerPlan: (id: string) => sld<PowerPlan>(`${one(id)}/power-plan`),
    protect: (id: string, value: boolean) => sld(`${one(id)}/protection`, put({ protected: value })),
    requireApproval: (id: string, value: boolean) =>
      sld(`${one(id)}/approval-requirement`, put({ requires_approval: value })),
  };
}
