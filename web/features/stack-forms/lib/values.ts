import type { FormField, FormValues, StackFormSchema } from "../types";

const live = (form: StackFormSchema) =>
  Object.entries(form.fields).filter(([, field]) => field.status !== "removed");

/** What the API answers instead of a sensitive value; sent back it means "keep". */
export const SECRET_PLACEHOLDER = "__sld_sensitive_unchanged__";

export const isBlank = (value: unknown) => value === undefined || value === null || value === "";

/** A field shows unless its `visible_when` rule points elsewhere. */
export function isVisible(field: FormField, values: FormValues): boolean {
  const rule = field.visible_when;
  return !rule || values[rule.field] === rule.equals;
}

/** Default of a field for an environment: its override there, else its own. */
export function defaultFor(field: FormField, environment: string): unknown {
  return environment in field.env_defaults ? field.env_defaults[environment] : field.default;
}

/** Starting values: what was there before (a clone, an edit), else defaults. */
export function initialValues(
  form: StackFormSchema,
  environment: string,
  previous: FormValues = {},
): FormValues {
  const entries = live(form).map(([name, field]) => [
    name,
    name in previous ? previous[name] : defaultFor(field, environment),
  ]);
  return { ...previous, ...Object.fromEntries(entries) };
}

/** Re-applies environment defaults to the fields nobody has edited yet. */
export function withEnvironment(
  form: StackFormSchema,
  values: FormValues,
  environment: string,
  touched: ReadonlySet<string>,
): FormValues {
  const updates = live(form)
    .filter(([name]) => !touched.has(name))
    .map(([name, field]) => [name, defaultFor(field, environment)]);
  return { ...values, ...Object.fromEntries(updates) };
}

/** The variables to send: hidden fields and blank secrets are left out, so
 *  Terraform falls back to the stack's own defaults. */
export function toVariables(form: StackFormSchema, values: FormValues): FormValues {
  const out: FormValues = {};
  for (const [name, value] of Object.entries(values)) {
    const field = form.fields[name];
    const hidden = field && !isVisible(field, values);
    const blankSecret = field?.sensitive && isBlank(value);
    if (!hidden && !blankSecret) out[name] = value;
  }
  return out;
}
