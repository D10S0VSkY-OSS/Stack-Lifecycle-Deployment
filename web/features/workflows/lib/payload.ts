import { parseDocument } from "yaml";
import { z } from "zod";
import type { WorkflowDef, WorkflowPayload } from "../types";

const definitionSchema = z.looseObject({
  environments: z.record(z.string(), z.unknown()).refine((e) => Object.keys(e).length > 0),
});

const formSchema = z.object({
  name: z.string().trim().min(1).max(100),
  squad: z.string().trim().min(1),
  description: z.string().trim(),
  definition: definitionSchema,
});

export interface WorkflowFormValues {
  name: string;
  squad: string;
  description: string;
  definition: string;
}

/** Validated payload, or the message key (in `workflows.*`) explaining why not. */
export type PayloadResult =
  | { ok: true; payload: WorkflowPayload; error?: undefined }
  | { ok: false; error: string; payload?: undefined };

export function payloadFromForm(values: WorkflowFormValues): PayloadResult {
  let definition: unknown;
  try {
    definition = JSON.parse(values.definition || "{}");
  } catch {
    return { ok: false, error: "invalidJson" };
  }
  const parsed = formSchema.safeParse({ ...values, definition });
  if (parsed.success) return { ok: true, payload: parsed.data as WorkflowPayload };
  const onDefinition = parsed.error.issues.some((i) => i.path[0] === "definition");
  return { ok: false, error: onDefinition ? "noEnvironments" : "required" };
}

/** Workflow files are a few KB; anything far bigger is refused before parsing. */
export const MAX_IMPORT_BYTES = 256 * 1024;

/** JSON or YAML (JSON is YAML too) with the core schema only: no custom tags,
 * bounded aliases, any warning or error rejects the file. */
export function parseImport(text: string): unknown {
  if (new Blob([text]).size > MAX_IMPORT_BYTES) throw new Error("importTooLarge");
  const doc = parseDocument(text, { schema: "core", customTags: [], uniqueKeys: true });
  if (doc.errors.length || doc.warnings.length) throw new Error("importInvalid");
  const value: unknown = doc.toJS({ maxAliasCount: 50 });
  if (typeof value !== "object" || value === null || Array.isArray(value)) throw new Error("importInvalid");
  return value;
}

/** Same normalisation as the legacy import: a full export or a bare definition. */
export function payloadFromImport(text: string, fallbackSquad: string): PayloadResult {
  let doc: unknown;
  try {
    doc = parseImport(text);
  } catch (err) {
    const tooLarge = (err as Error).message === "importTooLarge";
    return { ok: false, error: tooLarge ? "importTooLarge" : "importInvalid" };
  }
  const d = (typeof doc === "object" && doc !== null ? doc : {}) as Record<string, unknown>;
  const definition = "definition" in d ? d.definition : d;
  return payloadFromForm({
    name: typeof d.name === "string" && d.name ? d.name : "imported-workflow",
    squad: typeof d.squad === "string" && d.squad ? d.squad : fallbackSquad,
    description: typeof d.description === "string" ? d.description : "",
    definition: JSON.stringify(definition ?? {}),
  });
}

/** The exportable part of a workflow, in the order the legacy export used. */
export function exportShape(w: WorkflowDef): Record<string, unknown> {
  return {
    name: w.name,
    squad: w.squad,
    description: w.description,
    definition: w.definition ?? {},
  };
}

export const exportFilename = (w: WorkflowDef) =>
  `workflow-${w.name.replace(/[^A-Za-z0-9_-]/g, "_")}.yaml`;
