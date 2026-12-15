/** `${deployments.<id>.outputs.<name>}`: the API swaps it for that output at launch. */
export const outputRef = (deployId: number, output: string) => `\${deployments.${deployId}.outputs.${output}}`;

/** `${<step>.outputs.<name>}`: a workflow step reads an upstream step's output. */
export const stepOutputRef = (step: string, output: string) => `\${${step}.outputs.${output}}`;

const REF = /\$\{(deployments\.\d+|[A-Za-z0-9_-]+)\.outputs\.[A-Za-z0-9_-]+\}/;

/** A value with a reference: the form does not check it, the API resolves it at launch. */
export const isOutputRef = (value: unknown) => typeof value === "string" && REF.test(value);

/** The variables JSON with `name` set to `value`; unparsable JSON is replaced by a fresh object. */
export function withVariable(json: string, name: string, value: string): string {
  let current: Record<string, unknown> = {};
  try {
    const parsed: unknown = JSON.parse(json || "{}");
    if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) current = parsed as Record<string, unknown>;
  } catch {
    // shortcut: a broken JSON draft is dropped, the picker only runs on an explicit click
  }
  return JSON.stringify({ ...current, [name]: value }, null, 2);
}
