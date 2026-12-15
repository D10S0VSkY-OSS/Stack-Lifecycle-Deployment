import type { NodeKind, StepDef, Steps } from "../types";
import { kindOf, needsOf } from "./definition";

/** A short one-line summary of what a step does, per kind. */
const DETAIL: Record<NodeKind, (s: StepDef) => string> = {
  stack: (s) => [s.stack_name || "—", s.environment].filter(Boolean).join(" · "),
  rollback: (s) => `↺ ${s.target ?? "—"}`,
  approval: (s) => (s.approvers?.length ? s.approvers.join(", ") : "—"),
  condition: (s) =>
    s.condition?.node
      ? `${s.condition.node}.${s.condition.output} ${s.condition.op ?? "eq"} ${String(s.condition.value ?? "")}`.trim()
      : "—",
  join: () => "",
  trigger: () => "",
  delay: (s) => `${String(s.delay_seconds ?? 0)} s`,
  notify: (s) => s.message ?? "",
};

export const stepDetail = (step: StepDef) => DETAIL[kindOf(step)](step);
export const stepLabel = (key: string, step?: StepDef) => step?.name || key;

/** The editor's steps in the shape the canvas draws. */
export function flowSteps(steps: Steps) {
  return Object.entries(steps).map(([key, step]) => ({
    key,
    needs: needsOf(steps, key),
    when: step.when ?? inferredWhen(steps, key),
    kind: kindOf(step),
    label: stepLabel(key, step),
    detail: stepDetail(step),
    position: step.position ?? null,
  }));
}

/** A step named in someone's `on_failure` runs on failure even without `when`. */
function inferredWhen(steps: Steps, key: string) {
  const handler = Object.values(steps).some((s) => (s.on_failure ?? []).includes(key));
  return handler ? ("failure" as const) : ("success" as const);
}
