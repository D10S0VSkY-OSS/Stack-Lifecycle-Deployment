"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Button, Card, Input, Label } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import { roleSchema, type RoleForm } from "../lib/forms";
import { platformApi } from "../lib/platform-api";
import { ROLES_KEY, useCapabilities } from "../lib/use-roles";
import type { Role } from "../types";
import { FormError } from "./form-error";

const EMPTY: RoleForm = { key: "", label: "", description: "", capabilities: [] };

function saveRole(role: Role | null, form: RoleForm) {
  const body = { label: form.label, description: form.description || null, capabilities: form.capabilities };
  return role ? platformApi.updateRole(role.id, body) : platformApi.createRole({ ...body, key: form.key });
}

/** Create a custom role or edit one's label, description and capabilities (the key is fixed). */
export function RoleFormCard({ role, onDone }: { role: Role | null; onDone: () => void }) {
  const t = useTranslations("admin.roles");
  const qc = useQueryClient();
  const [form, setForm] = useState<RoleForm>(role ? { ...role, description: role.description ?? "" } : EMPTY);
  const [invalid, setInvalid] = useState(false);
  const save = useMutation({
    mutationFn: (f: RoleForm) => saveRole(role, f),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ROLES_KEY });
      setForm(EMPTY);
      onDone();
    },
  });
  const submit = () => {
    const parsed = roleSchema.safeParse(form);
    setInvalid(!parsed.success);
    if (parsed.success) save.mutate(parsed.data);
  };
  const set = (key: "key" | "label" | "description") => (e: { target: { value: string } }) =>
    setForm((f) => ({ ...f, [key]: e.target.value }));
  return (
    <Card className="flex flex-col gap-3 p-5">
      <h2 className="text-sm font-semibold text-muted-foreground">
        {role ? t("editTitle", { key: role.key }) : t("new")}
      </h2>
      <div className="grid gap-3 sm:grid-cols-3">
        <Field id="r-key" label={t("key")}>
          <Input aria-describedby="r-key-hint" id="r-key" onChange={set("key")} readOnly={Boolean(role)} value={form.key} />
          <span className="text-xs text-muted-foreground" id="r-key-hint">{t("keyHint")}</span>
        </Field>
        <Field id="r-label" label={t("label")}>
          <Input id="r-label" onChange={set("label")} value={form.label} />
        </Field>
        <Field id="r-desc" label={t("description")}>
          <Input id="r-desc" onChange={set("description")} value={form.description} />
        </Field>
      </div>
      <CapabilityPicker onChange={(capabilities) => setForm((f) => ({ ...f, capabilities }))} value={form.capabilities} />
      <FormActions onCancel={role ? onDone : undefined} onSubmit={submit} pending={save.isPending} submitLabel={role ? undefined : t("create")} />
      {invalid ? <p className="text-sm text-destructive" role="alert">{t("invalid")}</p> : null}
      <FormError error={save.error} />
    </Card>
  );
}

function Field({ id, label, children }: { id: string; label: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor={id}>{label}</Label>
      {children}
    </div>
  );
}

function CapabilityPicker({ value, onChange }: { value: string[]; onChange: (v: string[]) => void }) {
  const t = useTranslations("admin.roles");
  const { data: capabilities } = useCapabilities();
  const toggle = (c: string) => onChange(value.includes(c) ? value.filter((x) => x !== c) : [...value, c]);
  return (
    <fieldset className="flex flex-wrap gap-2 text-sm">
      <legend className="sld-label mb-1">{t("capabilities")}</legend>
      {(capabilities ?? []).map((c) => (
        <Button
          aria-pressed={value.includes(c)}
          key={c}
          onClick={() => toggle(c)}
          size="sm"
          title={c}
          type="button"
          variant={value.includes(c) ? "default" : "outline"}
        >
          {t(`caps.${c}`)}
        </Button>
      ))}
    </fieldset>
  );
}

function FormActions(props: { onSubmit: () => void; onCancel?: () => void; pending: boolean; submitLabel?: string }) {
  const t = useTranslations("common");
  return (
    <div className="flex items-center gap-3">
      <Button disabled={props.pending} onClick={props.onSubmit}>
        {props.pending ? t("saving") : (props.submitLabel ?? t("save"))}
      </Button>
      {props.onCancel ? <Button onClick={props.onCancel} variant="ghost">{t("cancel")}</Button> : null}
    </div>
  );
}
