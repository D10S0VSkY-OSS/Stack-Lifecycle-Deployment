"use client";

import { useState } from "react";
import { Button, Card } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import { toPayload, type StackForm } from "../lib/stack-payload";
import { useFormSource } from "../lib/use-form-source";
import { AboutFields, AccessFields, EngineFields, FormSection, RepoFields, type SetField } from "./stack-fields";
import { VariablesPreview } from "./variables-preview";

export interface StackFormCardProps {
  title: string;
  initial: StackForm;
  submitLabel: string;
  onSubmit: (payload: Record<string, unknown>) => void;
  onCancel?: () => void;
  pending: boolean;
  error: unknown;
}

type Invalid = { field: string; error: string } | null;

/** Create or edit a stack; validates locally, inline, before the API sees it. */
export function StackFormCard(props: StackFormCardProps) {
  const t = useTranslations("stacks");
  const sections = useTranslations("stackForm.newStack");
  const common = useTranslations("common");
  const [form, setForm] = useState<StackForm>(props.initial);
  const [invalid, setInvalid] = useState<Invalid>(null);
  const set: SetField = (key, value) => setForm((f) => ({ ...f, [key]: value }));
  // A form opened without a name registers a new stack; only then is a name suggested.
  const source = useFormSource(form, setForm, !props.initial.stack_name);
  const errorFor = (key: keyof StackForm) =>
    invalid?.field === key ? t("invalidField", { field: t(`fields.${key}`), error: invalid.error }) : undefined;
  const submit = () => {
    const result = toPayload(form);
    setInvalid("error" in result ? { field: result.field, error: result.error } : null);
    if (result.ok) props.onSubmit(result.payload);
  };
  const shared = { form, set, errorFor };
  return (
    <Card className="flex flex-col gap-4 p-5">
      <h2 className="text-sm font-semibold text-muted-foreground">{props.title}</h2>
      <FormSection title={sections("repo")}><RepoFields {...shared} source={source} /></FormSection>
      <FormSection title={sections("engine")}><EngineFields {...shared} source={source} /></FormSection>
      <FormSection title={sections("access")}><AccessFields {...shared} /></FormSection>
      <FormSection title={sections("about")}><AboutFields {...shared} /></FormSection>
      <VariablesPreview form={form} />
      <div className="flex items-center gap-3">
        <Button disabled={!form.stack_name || !form.git_repo || !form.description || props.pending} onClick={submit}>
          {props.pending ? common("saving") : props.submitLabel}
        </Button>
        {props.onCancel ? <Button onClick={props.onCancel} variant="ghost">{common("cancel")}</Button> : null}
      </div>
      {props.error ? <p className="text-sm text-destructive" role="alert">{String(props.error)}</p> : null}
    </Card>
  );
}
