import { isOutputRef } from "@/features/deployments/lib/output-ref";
import { z } from "zod";
import type { FormField, FormValues, Kind, StackFormSchema } from "../types";
import { isBlank, isVisible, SECRET_PLACEHOLDER } from "./values";

const object = z.record(z.string(), z.unknown());

/** Base type per kind; lenient like Terraform ("2" is a number). */
const BY_KIND: Record<Kind, () => z.ZodType> = {
  string: () => z.union([z.string(), z.number(), z.boolean()]),
  number: () => z.union([z.number(), z.string().regex(/^-?\d+(\.\d+)?$/, "number")]),
  bool: () => z.boolean(),
  list: () => z.array(z.unknown()),
  map: () => object,
  object: () => object,
  object_list: () => z.array(object),
  any: () => z.unknown(),
};

function withRules(field: FormField): z.ZodType {
  let schema = BY_KIND[field.kind]();
  const options = field.options.map(String);
  if (options.length) {
    const items = (v: unknown) => (Array.isArray(v) ? v : [v]);
    schema = schema.refine((v) => items(v).every((i) => options.includes(String(i))), "options");
  }
  const rx = patternOf(field.pattern);
  if (rx) schema = schema.refine((v) => typeof v !== "string" || rx.test(v), "pattern");
  return schema;
}

/** The API checks the pattern with Python's re; one JS cannot compile is left to it. */
function patternOf(pattern: string | null): RegExp | null {
  try {
    return pattern ? new RegExp(`^(?:${pattern})$`) : null;
  } catch {
    return null;
  }
}

const needed = (field: FormField) => field.required && isBlank(field.default);

/** Zod check of the deploy values under a stack form; the API checks again. */
export function formZod(form: StackFormSchema, values: FormValues): z.ZodType {
  const shape: Record<string, z.ZodType> = {};
  for (const [name, field] of Object.entries(form.fields)) {
    if (field.status === "removed" || !isVisible(field, values)) continue;
    if (field.sensitive && values[name] === SECRET_PLACEHOLDER) continue; // kept server-side
    const rules = withRules(field);
    shape[name] = needed(field)
      ? z.unknown().refine((v) => !isBlank(v), "required").pipe(rules)
      : z.union([z.null(), z.literal(""), rules]).optional();
  }
  return z.looseObject(shape);
}

/** Field → message key ("required", "options", "pattern", or a type issue). */
export function formErrors(form: StackFormSchema, values: FormValues): Record<string, string> {
  const parsed = formZod(form, values).safeParse(values);
  if (parsed.success) return {};
  const out: Record<string, string> = {};
  for (const issue of parsed.error.issues) {
    const key = String(issue.path[0] ?? "");
    if (isOutputRef(values[key])) continue; // resolved and checked by the API at launch
    out[key] ??= ["required", "options", "pattern"].includes(issue.message) ? issue.message : "type";
  }
  return out;
}
