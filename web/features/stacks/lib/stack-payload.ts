import { z } from "zod";
import type { StackRecord } from "../types";
import { parseEngineOptions } from "./engine-options";

/** The stack form as the inputs hold it (lists as comma text, options as JSON text). */
export interface StackForm {
  stack_name: string;
  git_repo: string;
  branch: string;
  iac_type: string;
  tf_version: string;
  project_path: string;
  squad_access: string;
  description: string;
  tags: string;
  engine_options: string;
  requires_admin_approval: boolean;
  /** Not editable here; carried so a save never clears it. */
  icon_path: string;
  /** A key of lib/icons.ts; "" = automatic (sent as null). */
  icon: string;
}

export const EMPTY_FORM: StackForm = {
  stack_name: "",
  git_repo: "",
  branch: "main",
  iac_type: "terraform",
  tf_version: "1.6.5",
  project_path: "",
  squad_access: "*",
  description: "",
  tags: "",
  engine_options: "{}",
  requires_admin_approval: false,
  icon_path: "",
  icon: "",
};

export function formFromStack(stack: StackRecord): StackForm {
  return {
    stack_name: stack.stack_name,
    git_repo: stack.git_repo,
    branch: stack.branch,
    iac_type: stack.iac_type ?? "terraform",
    tf_version: stack.tf_version,
    project_path: stack.project_path ?? "",
    squad_access: stack.squad_access.join(", "),
    description: stack.description,
    tags: (stack.tags ?? []).join(", "),
    engine_options: JSON.stringify(stack.engine_options ?? {}, null, 2),
    requires_admin_approval: Boolean(stack.requires_admin_approval),
    icon_path: stack.icon_path ?? "",
    icon: stack.icon ?? "",
  };
}

const list = (text: string) =>
  text.split(",").map((s) => s.trim()).filter(Boolean);

// Same input constraints as the API's StackCreate, so errors show before the round trip.
const Name = z.string().trim().regex(/^[A-Za-z0-9_-]{1,100}$/);
const GitUrl = z.string().trim().regex(/^[A-Za-z0-9@:/._-]{1,500}$/);
const GitRef = z.string().trim().regex(/^[A-Za-z0-9._/-]{0,255}$/);
const Version = z.string().trim().regex(/^[A-Za-z0-9._-]{1,50}$/);

const StackFormSchema = z
  .object({
    stack_name: Name,
    git_repo: GitUrl,
    branch: GitRef,
    tf_version: Version,
    project_path: GitRef,
    description: z.string().trim().min(1),
  })
  .loose();

export type StackPayloadResult =
  | { ok: true; payload: Record<string, unknown> }
  | { ok: false; field: string; error: string };

/** Validates the form and builds the full-body payload POST and PATCH /stacks expect. */
export function toPayload(form: StackForm): StackPayloadResult {
  const checked = StackFormSchema.safeParse(form);
  if (!checked.success) {
    const issue = checked.error.issues[0];
    return { ok: false, field: String(issue?.path[0] ?? ""), error: issue?.message ?? "" };
  }
  const options = parseEngineOptions(form.iac_type, form.engine_options);
  if ("error" in options) return { ok: false, field: "engine_options", error: options.error };
  const squads = list(form.squad_access);
  return {
    ok: true,
    payload: {
      stack_name: form.stack_name.trim(),
      git_repo: form.git_repo.trim(),
      branch: form.branch.trim(),
      iac_type: form.iac_type,
      tf_version: form.tf_version.trim(),
      project_path: form.project_path.trim(),
      squad_access: squads.length ? squads : ["*"],
      description: form.description.trim(),
      tags: list(form.tags),
      engine_options: options.value,
      icon_path: form.icon_path,
      icon: form.icon || null,
      requires_admin_approval: form.requires_admin_approval,
    },
  };
}
