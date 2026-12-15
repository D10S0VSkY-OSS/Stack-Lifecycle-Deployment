"use client";

import { Label } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import type { FormField, FormSection, FormValues, StackFormSchema } from "../types";
import { isVisible } from "../lib/values";
import { FieldWidget } from "./field-widgets";

/** Sections the API creates itself, with the English title it gives them. */
const BUILT_IN_TITLES: Record<string, string> = { variables: "Variables", unassigned: "Unassigned" };

/** Title of a section; the API's own titles are translated until someone renames them. */
export function useSectionTitle() {
  const t = useTranslations("stackForm.sections");
  return (section: FormSection) =>
    BUILT_IN_TITLES[section.id] === section.title ? t(section.id) : section.title;
}

interface FieldProps {
  id: string;
  name: string;
  field: FormField;
  value: unknown;
  error?: string;
  onChange: (value: unknown) => void;
}

function SchemaField({ id, name, field, value, error, onChange }: FieldProps) {
  const t = useTranslations("stackForm");
  const hints = [field.help, field.sensitive ? t("input.secretKept") : ""].filter(Boolean);
  const describedBy = [hints.length && `${id}-help`, error && `${id}-error`].filter(Boolean).join(" ");
  return (
    <div className="flex flex-col gap-1.5" data-field={name}>
      <Label htmlFor={id}>
        {field.label || name}
        {field.required ? <span aria-hidden className="text-destructive"> *</span> : null}
      </Label>
      <FieldWidget
        describedBy={describedBy || undefined}
        field={field}
        id={id}
        invalid={Boolean(error)}
        onChange={onChange}
        value={value}
      />
      {hints.length ? (
        <p className="text-xs text-muted-foreground" id={`${id}-help`}>{hints.join(" ")}</p>
      ) : null}
      {error ? (
        <p className="text-xs text-destructive" id={`${id}-error`} role="alert">{t(`errors.${error}`)}</p>
      ) : null}
    </div>
  );
}

export interface SchemaFormProps {
  form: StackFormSchema;
  values: FormValues;
  errors: Record<string, string>;
  onChange: (name: string, value: unknown) => void;
  idPrefix: string;
}

/** The deploy variables of a stack, laid out by its form: sections, widgets, conditions. */
export function SchemaForm({ form, values, errors, onChange, idPrefix }: SchemaFormProps) {
  const sectionTitle = useSectionTitle();
  const shown = (name: string) => {
    const field = form.fields[name];
    return field && field.status !== "removed" && isVisible(field, values);
  };
  return (
    <div className="flex flex-col gap-5">
      {form.sections.map((section) => {
        const names = section.fields.filter(shown);
        if (!names.length) return null;
        return (
          <fieldset className="m-0 flex min-w-0 flex-col gap-3 border-0 p-0" key={section.id}>
            {form.sections.length > 1 ? (
              <legend className="mb-2 text-sm font-semibold text-foreground">{sectionTitle(section)}</legend>
            ) : null}
            <div className="grid gap-3 sm:grid-cols-2">
              {names.map((name) => (
                <SchemaField
                  error={errors[name]}
                  field={form.fields[name] as FormField}
                  id={`${idPrefix}-${name}`}
                  key={name}
                  name={name}
                  onChange={(value) => onChange(name, value)}
                  value={values[name]}
                />
              ))}
            </div>
          </fieldset>
        );
      })}
    </div>
  );
}
