import type { StackRecord } from "../types";
import { readOptions } from "./engine-fields";
import type { StackForm } from "./stack-payload";
import type { SourceRefs, SourceStack } from "./stacks-v2";

/** URLs the API reads for the stack form: https or git://, valid as a stack's repo. */
export const readableRepo = (url: string) => /^(https|git):\/\/[A-Za-z0-9@:/._-]{3,490}$/.test(url.trim());

export const knownRef = (refs: SourceRefs | undefined, ref: string) =>
  Boolean(refs && (refs.branches.includes(ref) || refs.tags.includes(ref)));

const EXACT = /^v?\d+\.\d+\.\d+$/;
const defined = (o: Record<string, unknown>) =>
  Object.fromEntries(Object.entries(o).filter(([, v]) => v !== undefined && v !== ""));

export interface InferenceContext {
  creating: boolean;
  /** backend_url the workspace's Pulumi stacks use most; "" = none. */
  backendUrl: string;
}

/** Engine options a folder suggests; the worker needs exact versions, so a terragrunt
 *  terraform constraint is left for the user. */
const ENGINE_OPTIONS: Record<string, (stack: SourceStack, ctx: InferenceContext) => Record<string, unknown>> = {
  pulumi: (stack, ctx) =>
    defined({ backend_url: ctx.backendUrl, stack: stack.pulumi_stacks.length === 1 ? stack.pulumi_stacks[0] : undefined }),
  terragrunt: (stack) => defined({ tf_version: EXACT.test(stack.tf_version) ? stack.tf_version.replace(/^v/, "") : undefined }),
};

/** The form after the user picks a folder: its path and engine, the options it
 *  suggests and, on create, a name. Options already set for the same engine win;
 *  another engine starts from the suggested ones only. */
export function applySourceStack(form: StackForm, stack: SourceStack, ctx: InferenceContext, suggestedNames: string[]): StackForm {
  const kept = form.iac_type === stack.iac_type ? readOptions(form.engine_options) : {};
  const options = { ...(ENGINE_OPTIONS[stack.iac_type]?.(stack, ctx) ?? {}), ...kept };
  const nameIsOurs = !form.stack_name || suggestedNames.includes(form.stack_name);
  return {
    ...form,
    project_path: stack.path,
    iac_type: stack.iac_type,
    engine_options: JSON.stringify(options, null, 2),
    stack_name: ctx.creating && nameIsOurs ? stack.suggested_name : form.stack_name,
  };
}

/** The backend_url most of the workspace's Pulumi stacks use. */
export function commonBackendUrl(stacks: StackRecord[] | undefined): string {
  const counts = new Map<string, number>();
  for (const stack of stacks ?? []) {
    const url = stack.iac_type === "pulumi" ? stack.engine_options?.backend_url : undefined;
    if (typeof url === "string" && url) counts.set(url, (counts.get(url) ?? 0) + 1);
  }
  return [...counts].sort((a, b) => b[1] - a[1])[0]?.[0] ?? "";
}
