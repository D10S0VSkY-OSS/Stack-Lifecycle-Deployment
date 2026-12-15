"use client";

import { useState } from "react";
import { Button } from "@sld/ui";
import { usePreviewVariables } from "@/features/stack-forms/lib/queries";
import { initialValues } from "@/features/stack-forms/lib/values";
import { SchemaForm } from "@/features/stack-forms/ui/schema-form";
import type { FormValues } from "@/features/stack-forms/types";
import { useTranslations } from "@/lib/i18n-client";
import { readOptions } from "../lib/engine-fields";
import type { StackForm } from "../lib/stack-payload";

const list = (text: string) => text.split(",").map((s) => s.trim()).filter(Boolean);

/** "Load variables": reads variables.tf from the repo and shows the deploy form it gives. */
export function VariablesPreview({ form }: { form: StackForm }) {
  const t = useTranslations("stackForm.newStack");
  const preview = usePreviewVariables();
  const [edited, setEdited] = useState<FormValues>({});
  const load = () =>
    preview.mutate({
      git_repo: form.git_repo.trim(),
      branch: form.branch.trim() || "main",
      project_path: form.project_path.trim(),
      iac_type: form.iac_type,
      engine_options: readOptions(form.engine_options),
      squad_access: list(form.squad_access).length ? list(form.squad_access) : ["*"],
    });
  const schema = preview.data;
  const count = schema ? Object.keys(schema.fields).length : 0;
  return (
    <section aria-live="polite" className="flex flex-col gap-3 rounded-lg border border-dashed border-border p-4">
      <div className="flex flex-wrap items-center gap-3">
        <Button disabled={!form.git_repo.trim() || preview.isPending} onClick={load} type="button" variant="outline">
          {preview.isPending ? t("loadingVariables") : t("loadVariables")}
        </Button>
        {schema ? <h3 className="text-sm font-semibold">{t("variablesTitle", { count })}</h3> : null}
      </div>
      {preview.error ? <p className="text-sm text-destructive" role="alert">{preview.error.message}</p> : null}
      {schema && !count ? <p className="text-sm text-muted-foreground">{t("variablesEmpty")}</p> : null}
      {schema && count ? (
        <>
          <p className="text-xs text-muted-foreground">{t("variablesHint")}</p>
          <SchemaForm
            errors={{}}
            form={schema}
            idPrefix="pv"
            onChange={(name, value) => setEdited((v) => ({ ...v, [name]: value }))}
            values={{ ...initialValues(schema, "develop"), ...edited }}
          />
        </>
      ) : null}
    </section>
  );
}
