import { z } from "zod";
import { newIdempotencyKey } from "@/features/deployments/lib/runs-api";
import { pathKey } from "@/lib/path-id";
import { sld } from "@/lib/sld";

export interface ImportBlock {
  address: string;
  id: string;
}

export interface ImportInfraForm {
  name: string;
  /** Project slug and environment id of the workspace (v2), as the deploy form keeps them. */
  squad: string;
  environment: string;
  branch: string;
  project_path: string;
  tfvar_file: string;
  tf_version: string;
  variables: string;
  blocks: ImportBlock[];
}

const Name = z.string().trim().regex(/^[A-Za-z0-9_-]{1,100}$/);

const ImportSchema = z.object({
  name: Name,
  squad: z.string().trim().min(1).max(64),
  environment: z.string().trim().min(1).max(64),
  variables: z.string().transform((text, ctx) => {
    try {
      const value: unknown = JSON.parse(text.trim() || "{}");
      if (value && typeof value === "object" && !Array.isArray(value)) return value;
    } catch {
      /* reported below */
    }
    ctx.addIssue({ code: "custom", message: "variables" });
    return z.NEVER;
  }),
  blocks: z
    .array(z.object({ address: z.string().trim(), id: z.string().trim() }))
    .transform((blocks) => blocks.filter((b) => b.address && b.id))
    .refine((blocks) => blocks.length > 0, { message: "blocks" }),
});

export type ImportPayloadResult =
  | { ok: true; payload: Record<string, unknown> }
  | { ok: false; field: string };

const optional = (value: string) => value.trim() || undefined;

/** `POST /workspaces/{ws}/imports` body: the stack's plan plus the resources to adopt. */
export function importPayload(stackName: string, form: ImportInfraForm): ImportPayloadResult {
  const checked = ImportSchema.safeParse(form);
  if (!checked.success) return { ok: false, field: String(checked.error.issues[0]?.path[0] ?? "") };
  const { name, squad, environment, variables, blocks } = checked.data;
  const extras = {
    branch: optional(form.branch),
    tfvar_file: optional(form.tfvar_file),
    project_path: optional(form.project_path),
    tf_version: optional(form.tf_version),
  };
  const set = Object.fromEntries(Object.entries(extras).filter(([, v]) => v !== undefined));
  return {
    ok: true,
    payload: { name, stack: stackName, project: squad, environment, variables, import_blocks: blocks, ...set },
  };
}

/** Queues the import in workspace `ws`: a plan, never an apply; one key per click. */
export function runImport(ws: string, payload: Record<string, unknown>) {
  return sld<{ deployment_id: string; task_id: string }>(`/api/v2/workspaces/${pathKey(ws)}/imports`, {
    method: "POST",
    headers: { "Idempotency-Key": newIdempotencyKey() },
    body: JSON.stringify(payload),
  });
}
