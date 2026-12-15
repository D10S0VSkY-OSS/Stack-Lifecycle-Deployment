import { z } from "zod";

/** Mirrors the API's input constraints (deploy/domain/entities/deploy.py). */
const NAME = /^[A-Za-z0-9_-]+$/;
const GIT_REF = /^[A-Za-z0-9._/-]*$/;
const FILE_NAME = /^[A-Za-z0-9._-]*$/;
const TAG = /^[A-Za-z0-9 _-]+$/;

const name = z.string().trim().min(1, "required").max(100).regex(NAME, "invalidName");

/** "a, b ,," → ["a", "b"]. */
export function parseTags(raw: string): string[] {
  return raw.split(",").map((t) => t.trim()).filter(Boolean);
}

function parseVariables(raw: string, ctx: z.RefinementCtx): Record<string, unknown> {
  try {
    const value: unknown = JSON.parse(raw.trim() || "{}");
    if (value && typeof value === "object" && !Array.isArray(value)) {
      return value as Record<string, unknown>;
    }
  } catch {
    // reported below
  }
  ctx.addIssue({ code: "custom", message: "invalidVariables", path: ["variables"] });
  return z.NEVER;
}

/** Fields an existing deployment can change (PATCH …/{id} and …/{id}/plan). */
export const definitionSchema = z.object({
  stack_branch: z.string().trim().max(255).regex(GIT_REF, "invalidPath"),
  project_path: z.string().trim().max(500).regex(GIT_REF, "invalidPath"),
  tfvar_file: z.string().trim().max(255).regex(FILE_NAME, "invalidFile"),
  tf_version: z.string().trim().max(50),
  tags: z
    .string()
    .transform(parseTags)
    .refine((tags) => tags.every((t) => t.length <= 50 && TAG.test(t)), "invalidTags"),
  variables: z.string().transform(parseVariables),
});

export const newDeploySchema = definitionSchema.extend({
  stack_name: name,
  name,
  squad: name,
  environment: name,
});

export const editDeploySchema = definitionSchema.extend({
  webhook_url: z.union([z.literal(""), z.url("invalidUrl")]),
});

export type DefinitionForm = z.input<typeof definitionSchema>;
export type NewDeployForm = z.input<typeof newDeploySchema>;
export type EditDeployForm = z.input<typeof editDeploySchema>;

/** Field → message key of the first issue, for inline errors. */
export function fieldErrors(error: z.ZodError): Record<string, string> {
  const out: Record<string, string> = {};
  for (const issue of error.issues) {
    const key = String(issue.path[0] ?? "form");
    out[key] ??= issue.message;
  }
  return out;
}

/** POST body for /plan/ and /deployments/; a blank version keeps the stack's. */
export function toCreatePayload(form: z.output<typeof newDeploySchema>) {
  const { tf_version, tags, ...rest } = form;
  return { ...rest, tags, tf_version: tf_version || undefined };
}

/** PATCH body; the webhook is only sent when set (the API does not return it). */
export function toUpdatePayload(form: z.output<typeof editDeploySchema>) {
  const { webhook_url, ...rest } = form;
  return { ...rest, webhook_url: webhook_url || undefined };
}
