import type { StatusTone } from "@sld/ui/progress";

/** Board columns, in the order a deployment moves through them. */
export const STAGES = ["pending", "planning", "planned", "applying", "deployed", "failed", "destroyed"] as const;
export type DeployStage = (typeof STAGES)[number];

/** Worker task state → column. Celery reports unknown or expired ids as PENDING. */
const BY_STATE: Record<string, DeployStage> = {
  PENDING: "pending",
  RECEIVED: "pending",
  RETRY: "pending",
  STARTED: "planning",
  PLANNING: "planning",
  APPLYING: "applying",
  DESTROYING: "applying",
  SUCCESS: "deployed",
  FAILURE: "failed",
  REVOKED: "failed",
};

/** Where a finished run lands, by the deployment's last action: a plan deploys nothing. */
const SUCCESS_BY_ACTION: Record<string, DeployStage> = {
  plan: "planned",
  import: "planned",
  destroy: "destroyed",
};

/**
 * A state the board does not know lands in "pending": it never claims a failure it can't see.
 * A successful run is "deployed" unless its action only planned or destroyed.
 */
export function stageOf(state: string | undefined, action?: string | null): DeployStage {
  const stage = (state ? BY_STATE[state.toUpperCase()] : undefined) ?? "pending";
  if (stage !== "deployed") return stage;
  return SUCCESS_BY_ACTION[action?.toLowerCase() ?? ""] ?? stage;
}

/** Colour and how far along the lifecycle each column is. */
export const STAGE_LOOK: Record<
  DeployStage,
  { tone: Exclude<StatusTone, "red">; progress: number }
> = {
  pending: { tone: "slate", progress: 10 },
  planning: { tone: "cyan", progress: 35 },
  planned: { tone: "cyan", progress: 50 },
  applying: { tone: "ink", progress: 70 },
  deployed: { tone: "green", progress: 100 },
  failed: { tone: "orange", progress: 100 },
  destroyed: { tone: "slate", progress: 100 },
};
