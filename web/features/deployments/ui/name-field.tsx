"use client";

import { Input } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import { useSuggestedName } from "../lib/use-deploy-names";
import { FormField } from "./form-field";

type Form = { name: string; stack_name: string; squad: string };

/** The deployment's name, suggested from stack and environment, with a live check. */
export function NameField({ form, environmentSlug, errors, onChange }: {
  form: Form;
  environmentSlug: string;
  errors: Record<string, string>;
  onChange: (key: "name", value: string) => void;
}) {
  const t = useTranslations("deploys");
  const taken = useSuggestedName(form, environmentSlug, (name) => onChange("name", name));
  const error = errors.name ? t(`errors.${errors.name}`) : taken ? t("new.nameTaken") : undefined;
  return (
    <FormField error={error} id="d-name" label={t("fields.name")}>
      <Input
        aria-describedby={error ? "d-name-error" : taken === false ? "d-name-free" : undefined}
        aria-invalid={Boolean(error)}
        id="d-name"
        onChange={(e) => onChange("name", e.target.value)}
        value={form.name}
      />
      {taken === false && !error ? (
        <p className="text-xs text-muted-foreground" id="d-name-free" role="status">{t("new.nameFree")}</p>
      ) : null}
    </FormField>
  );
}
