import { z } from "zod";

/** Engines the worker can run, see `sld-worker/CONTRACT.md`. */
const RELEASE = /^[a-z0-9]([-a-z0-9]{0,51}[a-z0-9])?$/;
export const IAC_TYPES = [
  "terraform", "tofu", "terragrunt", "pulumi", "cloudformation", "cdk", "ansible", "helm", "kustomize",
] as const; // prettier-ignore
export type IacType = (typeof IAC_TYPES)[number];

const insideStack = (path: string) => !path.startsWith("/") && !path.split("/").includes("..");

// sld-worker/src/worker/providers/hashicorp/provider_pins.py: exact versions only.
const providerPins = z.strictObject({
  provider_versions: z
    .record(
      z.string().regex(/^([a-z0-9.-]+\/)?[a-z0-9_-]+\/[a-z0-9_-]+$/),
      z.string().regex(/^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.]+)?$/),
    )
    .optional(),
});

// Mirrors the worker's pydantic models (extra="forbid"), so a bad option fails here first.
const SCHEMAS: Record<IacType, z.ZodType> = {
  terraform: providerPins,
  tofu: providerPins,
  terragrunt: z.strictObject({
    tf_binary: z.enum(["terraform", "tofu"]).optional(),
    tf_version: z.string().optional(),
    flags: z.record(z.string(), z.union([z.boolean(), z.number(), z.string(), z.array(z.string())])).optional(),
    tf_args: z.array(z.string()).optional(),
    sld_backend: z.boolean().nullable().optional(),
  }),
  pulumi: z.strictObject({
    backend_url: z.string().min(1).refine((url) => !url.startsWith("file://"), {
      message: "backend_url must be persistent; file:// is wiped",
    }),
    stack: z.string().nullable().optional(),
    secrets_provider: z.string().nullable().optional(),
    refresh: z.boolean().optional(),
  }),
  cloudformation: z.strictObject({
    template_file: z.string().refine(insideStack, {
      message: "template_file must be a path inside the stack",
    }).optional(),
    stack_name: z.string().nullable().optional(),
    capabilities: z.array(z.string()).optional(),
    tags: z.record(z.string(), z.string()).optional(),
    role_arn: z.string().nullable().optional(),
  }),
  cdk: z.strictObject({
    stacks: z.array(z.string()).optional(),
    toolkit_stack_name: z.string().nullable().optional(),
    exclusively: z.boolean().optional(),
  }),
  ansible: z.strictObject({
    playbook: z.string().refine(insideStack, { message: "playbook must be a path inside the stack" }).optional(),
    inventory: z.string().refine(insideStack, { message: "inventory must be a path inside the stack" }).nullable().optional(),
    limit: z.string().nullable().optional(),
    tags: z.array(z.string().regex(/^[A-Za-z0-9_.-]+$/)).optional(),
  }),
  helm: z.strictObject({
    chart: z.string().optional(),
    // A chart repository: `chart` is then the chart's name in it, not a path.
    repository: z.string().regex(/^https:\/\/[^\s@]+$/, { message: "repository: an https URL" }).optional(),
    version: z.string().regex(/^[0-9A-Za-z.+^~<>=*, -]{1,64}$/).optional(),
    release: z.string().regex(RELEASE, { message: "release: lowercase letters, digits and '-'" }).nullable().optional(),
    namespace: z.string().regex(RELEASE, { message: "namespace: lowercase letters, digits and '-'" }).optional(),
    values_files: z.array(z.string().refine(insideStack, { message: "values files must be inside the stack" })).optional(),
    create_namespace: z.boolean().optional(),
  }).superRefine((o, ctx) => {
    const ok = o.repository ? /^[a-z0-9][a-z0-9._-]{0,99}$/.test(o.chart ?? "") : !o.chart || insideStack(o.chart);
    if (!ok) ctx.addIssue({ code: "custom", message: "chart: a path inside the stack, or a chart name with a repository" });
    if (o.version && !o.repository) ctx.addIssue({ code: "custom", message: "version needs a repository" });
  }),
  kustomize: z.strictObject({
    path: z.string().refine(insideStack, { message: "path must be inside the stack" }).optional(),
  }),
};

export type EngineOptionsResult =
  | { ok: true; value: Record<string, unknown> }
  | { ok: false; error: string };

/** Parses the JSON editor text and checks it against the engine's options. */
export function parseEngineOptions(iacType: string, text: string): EngineOptionsResult {
  let raw: unknown;
  try {
    raw = JSON.parse(text.trim() || "{}");
  } catch {
    return { ok: false, error: "invalid JSON" };
  }
  const schema = SCHEMAS[iacType as IacType];
  if (!schema) return { ok: false, error: `iac_type ${iacType}` };
  const parsed = schema.safeParse(raw);
  if (parsed.success) return { ok: true, value: raw as Record<string, unknown> };
  return {
    ok: false,
    error: parsed.error.issues.map((i) => [i.path.join("."), i.message].filter(Boolean).join(": ")).join("; "),
  };
}
