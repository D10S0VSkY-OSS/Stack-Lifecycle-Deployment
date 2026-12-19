import type { DeployStage } from "@/features/deployments/lib/stage";

/** The whole way from a request to something running, without a technical word. */
export const STEPS = [
  "understand",
  "pieces",
  "design",
  "save",
  "plan",
  "approve",
  "create",
] as const;
export type StepKey = (typeof STEPS)[number];
export type StepState = "done" | "running" | "waiting" | "failed" | "todo";

/** `review`: nothing saved yet; `saving`: going to the repository; `sent`: a run exists. */
export type Situation = {
  status: "review" | "saving" | "planning" | "sent";
  failed: boolean;
  stage?: DeployStage;
  /** The deployment's last action: what a pending or failed run was doing. */
  action?: string | null;
};

const at = (key: StepKey, state: StepState): Record<StepKey, StepState> => {
  const now = STEPS.indexOf(key);
  return Object.fromEntries(
    STEPS.map((step, i) => [step, i < now ? "done" : i === now ? state : "todo"]),
  ) as Record<StepKey, StepState>;
};

/** Where each step is; only a person moves `approve` on. */
export function stepStates({
  status,
  failed,
  stage,
  action,
}: Situation): Record<StepKey, StepState> {
  if (status === "review") return at("design", "waiting");
  if (status === "saving") return at("save", failed ? "failed" : "running");
  if (status === "planning") return at("plan", failed ? "failed" : "running");
  const planned = !action || action.toLowerCase() === "plan";
  if (stage === "planned") return at("approve", "waiting");
  if (stage === "deployed") return at("create", "done");
  if (stage === "failed") return at(planned ? "plan" : "create", "failed");
  // Destroyed: nothing of it is left, so creating it again is a person's decision too.
  if (stage === "destroyed") return at("approve", "waiting");
  return at(planned ? "plan" : "create", "running");
}
