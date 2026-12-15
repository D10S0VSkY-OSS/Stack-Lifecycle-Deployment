import type { NodeKind, NodeWhen, StepDef, Steps } from "../types";

/** Pure edits of a workflow's steps. Canvas, kanban, list and JSON views are all
 * projections of the same `Steps` map, and every change goes through here. */

export const kindOf = (step: StepDef): NodeKind => step.kind ?? "stack";
export const whenOf = (step: StepDef): NodeWhen => step.when ?? "success";
export const stageOf = (step: StepDef): string => step.stage ?? step.environment ?? "";

/** Steps the given one waits for, with `on_failure` sugar folded in. */
export function needsOf(steps: Steps, key: string): string[] {
  const fromSugar = Object.entries(steps)
    .filter(([, s]) => (s.on_failure ?? []).includes(key))
    .map(([k]) => k);
  return [...new Set([...(steps[key]?.needs ?? []), ...fromSugar])];
}

function uniqueKey(steps: Steps, base: string): string {
  let n = 1;
  while (steps[`${base}_${String(n)}`]) n += 1;
  return `${base}_${String(n)}`;
}

const STARTERS: Record<NodeKind, StepDef> = {
  stack: { kind: "stack", stack_name: "", environment: "dev" },
  rollback: { kind: "rollback", when: "failure" },
  approval: { kind: "approval", approvers: [] },
  condition: { kind: "condition", condition: { node: "", output: "", op: "eq" } },
  join: { kind: "join" },
  trigger: { kind: "trigger" },
  delay: { kind: "delay", delay_seconds: 60 },
  notify: { kind: "notify", message: "" },
};

/** Adds a step (after `after`, when given) and returns the new map and key. */
export function addStep(steps: Steps, kind: NodeKind, after?: string, stage?: string) {
  const key = uniqueKey(steps, kind);
  const step: StepDef = { ...STARTERS[kind], ...(after ? { needs: [after] } : {}) };
  if (stage) step.stage = stage;
  if (kind === "rollback" && after) step.target = after;
  return { steps: { ...steps, [key]: step }, key };
}

const drop = (list: string[] | undefined, key: string) => (list ?? []).filter((k) => k !== key);

/** Removes a step and every reference to it. */
export function removeStep(steps: Steps, key: string): Steps {
  const next: Steps = {};
  for (const [k, s] of Object.entries(steps)) {
    if (k === key) continue;
    next[k] = { ...s, needs: drop(s.needs, key), on_failure: drop(s.on_failure, key) };
    if (!next[k].on_failure?.length) delete next[k].on_failure;
    if (s.target === key) delete next[k].target;
  }
  return next;
}

/** True when `to` already (transitively) feeds `from`, so from→to closes a loop. */
export function wouldCycle(steps: Steps, from: string, to: string): boolean {
  if (from === to) return true;
  const seen = new Set<string>();
  const stack = [from];
  while (stack.length) {
    const current = stack.pop() as string;
    if (current === to) return true;
    if (seen.has(current)) continue;
    seen.add(current);
    stack.push(...needsOf(steps, current));
  }
  return false;
}

/** `to` waits for `from`; `when` (from the source handle) sets how. No-op on a cycle. */
export function connect(steps: Steps, from: string, to: string, when?: NodeWhen): Steps {
  const target = steps[to];
  if (!steps[from] || !target || wouldCycle(steps, from, to)) return steps;
  const needs = [...new Set([...(target.needs ?? []), from])];
  return { ...steps, [to]: { ...target, needs, ...(when ? { when } : {}) } };
}

export function disconnect(steps: Steps, from: string, to: string): Steps {
  const target = steps[to];
  if (!target) return steps;
  const needs = drop(target.needs, from);
  // A step left without inputs has no outcome to wait on: back to the default gate.
  const gate = needs.length ? {} : { when: undefined };
  return {
    ...steps,
    [to]: { ...target, needs, ...gate },
    [from]: { ...steps[from], on_failure: drop(steps[from]?.on_failure, to) },
  };
}

export function updateStep(steps: Steps, key: string, patch: Partial<StepDef>): Steps {
  return steps[key] ? { ...steps, [key]: { ...steps[key], ...patch } } : steps;
}

/** Moving a stack card to another column also deploys it to that environment. */
export function moveToStage(steps: Steps, key: string, stage: string): Steps {
  const step = steps[key];
  if (!step) return steps;
  const environment = kindOf(step) === "stack" ? { environment: stage } : {};
  return updateStep(steps, key, { stage, ...environment });
}

/** Ordered stages: dev → pre → pro first, then any others in first-seen order. */
export function stagesOf(steps: Steps, base = ["dev", "pre", "pro"]): string[] {
  const seen = Object.values(steps).map(stageOf).filter(Boolean);
  return [...new Set([...base, ...seen])];
}
