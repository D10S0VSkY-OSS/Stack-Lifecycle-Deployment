"use client";

import { Input } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import { FormField } from "./form-field";

export type Values = Record<string, string>;

/** Text inputs from a list of field keys, with inline validation messages. */
export function TextFields({
  keys,
  values,
  errors,
  onChange,
  prefix,
}: {
  keys: readonly string[];
  values: Values;
  errors: Values;
  onChange: (key: string, value: string) => void;
  prefix: string;
}) {
  const t = useTranslations("deploys");
  return keys.map((key) => (
    <FormField
      error={errors[key] ? t(`errors.${errors[key]}`) : undefined}
      id={`${prefix}-${key}`}
      key={key}
      label={t(`fields.${key}`)}
    >
      <Input
        aria-describedby={errors[key] ? `${prefix}-${key}-error` : undefined}
        aria-invalid={Boolean(errors[key])}
        id={`${prefix}-${key}`}
        onChange={(e) => onChange(key, e.target.value)}
        value={values[key] ?? ""}
      />
    </FormField>
  ));
}
