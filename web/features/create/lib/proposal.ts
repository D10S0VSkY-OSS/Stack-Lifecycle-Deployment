import { z } from "zod";

/** What `ui_propose_stack` hands over: a composition the API already checked. */
export const ProposalSchema = z.object({
  action: z.literal("propose_stack"),
  stack_name: z.string().regex(/^[a-z][a-z0-9_]{1,49}$/),
  official: z.boolean(),
  spec: z
    .object({
      cloud: z.string().optional(),
      summary: z.string().max(400).default(""),
      variables: z
        .array(
          z
            .object({
              name: z.string().max(40),
              type: z.string().default("string"),
              description: z.string().max(200).default(""),
              value: z.unknown(),
            })
            .passthrough(),
        )
        .max(40)
        .default([]),
    })
    .passthrough(),
  modules: z
    .array(
      z.object({
        id: z.string().max(60),
        source: z.string().max(400),
        version: z.string().max(100),
        official: z.boolean(),
        purpose: z.string().max(200).default(""),
      }),
    )
    .min(1)
    .max(12),
  project: z.string().max(64).nullish(),
  environment: z.string().max(64).nullish(),
});
export type Proposal = z.output<typeof ProposalSchema>;

type Variable = Proposal["spec"]["variables"][number];
export type Values = Record<string, string>;

const blank = (v: Variable) =>
  v.type === "string" && typeof v.value === "string" && !v.value.trim();

/** What was left for the person to fill in. An empty Google project is optional: the API
 *  then uses the connected account's. */
export const boxes = ({ spec }: Proposal) =>
  spec.variables.filter(blank).map(({ name, description }) => ({
    name,
    label: description || name,
    optional: name === "project_id" && spec.cloud === "gcp",
  }));

export function fill(proposal: Proposal, values: Values): Proposal {
  const variables = proposal.spec.variables.map((v) =>
    blank(v) ? { ...v, value: values[v.name]?.trim() ?? "" } : v,
  );
  return { ...proposal, spec: { ...proposal.spec, variables } };
}

export type PlanSummary = { add: number; change: number; destroy: number };

const ANSI = /\u001b\[[0-9;]*m/g;
const PLAN = /Plan: (?:\d+ to import, )?(\d+) to add, (\d+) to change, (\d+) to destroy/g;

/** How many things a plan's log says will change; null when it does not say. */
export function planSummary(log: string): PlanSummary | null {
  const text = log.replace(ANSI, "");
  const last = [...text.matchAll(PLAN)].at(-1);
  if (last) return { add: Number(last[1]), change: Number(last[2]), destroy: Number(last[3]) };
  return /No changes\./.test(text) ? { add: 0, change: 0, destroy: 0 } : null;
}
