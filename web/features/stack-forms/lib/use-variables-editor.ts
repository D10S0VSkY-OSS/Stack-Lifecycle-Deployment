"use client";

import { useEffect, useState } from "react";
import type { FormValues, StackFormSchema } from "../types";
import { useStackForm } from "./queries";
import { initialValues, toVariables, withEnvironment } from "./values";
import { formErrors } from "./zod-schema";

function parseObject(json: string): FormValues {
  try {
    const value: unknown = JSON.parse(json || "{}");
    return value && typeof value === "object" && !Array.isArray(value) ? (value as FormValues) : {};
  } catch {
    return {};
  }
}

const stringify = (form: StackFormSchema, values: FormValues) =>
  JSON.stringify(toVariables(form, values), null, 2);

/** Deploy variables edited through the stack form; the JSON text stays the payload,
 *  so the rest of the deploy form keeps working unchanged. */
export function useVariablesEditor(
  stackId: number | undefined,
  environment: string,
  json: string,
  setJson: (json: string) => void,
) {
  const query = useStackForm(stackId);
  const form = query.data && Object.keys(query.data.fields).length ? query.data : null;
  const [values, setValues] = useState<FormValues>({});
  const [touched, setTouched] = useState<ReadonlySet<string>>(new Set());
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [jsonMode, setJsonMode] = useState(false);

  const load = (next: FormValues) => {
    if (!form) return;
    setValues(next);
    setJson(stringify(form, next));
  };
  /** Values already in the JSON (a clone, a JSON edit) count as chosen:
   *  an environment change must not overwrite them with defaults. */
  const seed = () => {
    const given = parseObject(json);
    setTouched(new Set(Object.keys(given)));
    if (form) load(initialValues(form, environment, given));
  };
  // A new stack's form (or a clone's values) seeds the editor once per form.
  useEffect(() => {
    seed();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- seeds once per form, by design
  }, [form]);
  useEffect(() => {
    if (form) load(withEnvironment(form, values, environment, touched));
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only an environment change re-seeds
  }, [environment]);

  const set = (name: string, value: unknown) => {
    setTouched((t) => new Set(t).add(name));
    // A fixed field drops its error at once; the next submit checks it again.
    setErrors(({ [name]: _fixed, ...rest }) => rest);
    load({ ...values, [name]: value });
  };
  /** Values from an uploaded file win over what is there; they count as chosen. */
  const importValues = (given: FormValues) => {
    setTouched((t) => new Set([...t, ...Object.keys(given)]));
    if (form && !jsonMode) load({ ...values, ...given });
    else setJson(JSON.stringify({ ...parseObject(json), ...given }, null, 2));
  };
  const toggleJson = () => {
    if (jsonMode) seed();
    setJsonMode((mode) => !mode);
  };
  /** Client-side check; true when the payload may go to the API. */
  const validate = () => {
    const found = form && !jsonMode ? formErrors(form, values) : {};
    setErrors(found);
    return Object.keys(found).length === 0;
  };
  return { form, loading: query.isLoading, values, errors, set, validate, jsonMode, toggleJson, importValues };
}

export type VariablesEditorState = ReturnType<typeof useVariablesEditor>;
