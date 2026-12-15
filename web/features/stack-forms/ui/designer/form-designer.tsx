"use client";

import { useState } from "react";
import { Button, Card, Input, Label } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import type { FormValues, StackFormSchema } from "../../types";
import { toSaveBody, withUnassigned } from "../../lib/designer";
import { useSaveStackForm } from "../../lib/queries";
import { initialValues } from "../../lib/values";
import { formErrors } from "../../lib/zod-schema";
import { SchemaForm } from "../schema-form";
import { FieldOutline } from "./field-outline";
import { FieldProperties } from "./field-properties";

function Panel({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <Card className="flex min-w-0 flex-col gap-3 p-4">
      <h3 className="text-xs font-semibold text-muted-foreground">{title}</h3>
      {children}
    </Card>
  );
}

/** Live preview of the deploy form being designed, with its own scratch values. */
function Preview({ form }: { form: StackFormSchema }) {
  const t = useTranslations("stackForm.designer");
  const [environment, setEnvironment] = useState("develop");
  const [edited, setEdited] = useState<FormValues>({});
  const values = { ...initialValues(form, environment), ...edited };
  // Only fields the person has touched show their errors: an untouched form is not wrong yet.
  const errors = Object.fromEntries(Object.entries(formErrors(form, values)).filter(([name]) => name in edited));
  return (
    <div className="flex flex-col gap-4">
      <div className="flex max-w-56 flex-col gap-1.5">
        <Label htmlFor="designer-env">{t("environment")}</Label>
        <Input id="designer-env" onChange={(e) => setEnvironment(e.target.value)} value={environment} />
      </div>
      <SchemaForm
        errors={errors}
        form={form}
        idPrefix="preview"
        onChange={(name, value) => setEdited((v) => ({ ...v, [name]: value }))}
        values={values}
      />
    </div>
  );
}

/** No-code editor of a stack's deploy form: outline, live preview, properties. */
export function FormDesigner({ stackId, initial, onClose }: { stackId: number; initial: StackFormSchema; onClose: () => void }) {
  const t = useTranslations("stackForm.designer");
  const start = withUnassigned(initial);
  const [draft, setDraft] = useState(start);
  const [selected, setSelected] = useState<string | null>(start.sections[0]?.fields[0] ?? null);
  const save = useSaveStackForm(stackId);
  return (
    <section aria-label={t("title")} className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-2">
        <p className="flex-1 text-sm text-muted-foreground">{t("intro")}</p>
        <Button disabled={save.isPending} onClick={() => save.mutate(toSaveBody(draft), { onSuccess: setDraft })}>
          {t("save")}
        </Button>
        <Button onClick={() => setDraft(start)} variant="outline">{t("reset")}</Button>
        <Button onClick={onClose} variant="ghost">{t("close")}</Button>
      </div>
      <p aria-live="polite" className="text-sm">
        {save.isSuccess ? <span className="text-success">{t("saved")}</span> : null}
        {save.error ? <span className="text-destructive" role="alert">{save.error.message}</span> : null}
      </p>
      <div className="grid gap-3 xl:grid-cols-[minmax(0,1.15fr)_minmax(0,1.3fr)_minmax(0,1fr)]">
        <Panel title={t("outline")}>
          <FieldOutline form={draft} onChange={setDraft} onSelect={setSelected} selected={selected} />
        </Panel>
        <Panel title={t("preview")}>
          <Preview form={draft} />
        </Panel>
        <Panel title={t("properties")}>
          {selected && draft.fields[selected] ? (
            <FieldProperties form={draft} key={selected} name={selected} onChange={setDraft} />
          ) : (
            <p className="text-sm text-muted-foreground">{t("pickField")}</p>
          )}
        </Panel>
      </div>
    </section>
  );
}
