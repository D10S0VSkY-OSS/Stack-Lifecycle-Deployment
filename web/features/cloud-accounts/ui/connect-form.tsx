"use client";

import { useState } from "react";
import { Button, Input, Label, Textarea } from "@sld/ui";
import { SegmentedControl } from "@sld/ui/segmented";
import { useTranslations } from "@/lib/i18n-client";
import { useCloudAccountWrite, type ProviderCard } from "../lib/api";
import { toCreate, type FormValues } from "../lib/form";
import { BindingsEditor } from "./bindings-editor";
import { CredentialFields, SettingFields } from "./provider-fields";

const EMPTY: FormValues = {
  name: "",
  mode: "credentials",
  region: "eu-west-1",
  settings: {},
  credentials: {},
  variables: "",
  rows: [{ project: "", environment: "" }],
};

/** A new account of one provider: its fields, where it applies, then the check starts. */
export function ConnectForm({ ws, card, onDone }: {
  ws: string | undefined;
  card: ProviderCard;
  onDone: () => void;
}) {
  const t = useTranslations("cloudAccounts");
  const [f, setF] = useState<FormValues>(EMPTY);
  const set = (patch: Partial<FormValues>) => setF((v) => ({ ...v, ...patch }));
  const write = useCloudAccountWrite(ws);
  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    write.mutate({ method: "POST", path: "", body: toCreate(card, f) }, { onSuccess: onDone });
  };
  const prefix = `ca-${card.key}`;
  return (
    <form className="flex flex-col gap-4" onSubmit={submit}>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor={`${prefix}-name`}>{t("fields.name")}</Label>
        <Input
          id={`${prefix}-name`}
          maxLength={120}
          onChange={(e) => set({ name: e.target.value })}
          required
          value={f.name}
        />
      </div>
      {card.modes.length > 1 ? (
        <SegmentedControl
          label={t("mode.label")}
          onChange={(mode) => set({ mode: mode as FormValues["mode"] })}
          options={card.modes.map((m) => ({ id: m, label: t(`mode.${m}`) }))}
          value={f.mode}
        />
      ) : null}
      {card.key === "aws" ? (
        <div className="flex flex-col gap-1.5">
          <Label htmlFor={`${prefix}-region`}>{t("fields.region")}</Label>
          <Input id={`${prefix}-region`} onChange={(e) => set({ region: e.target.value })} value={f.region} />
        </div>
      ) : null}
      <SettingFields card={card} prefix={prefix} values={f.settings} onChange={(settings) => set({ settings })} />
      {f.mode === "credentials" ? (
        <CredentialFields card={card} prefix={prefix} values={f.credentials} onChange={(credentials) => set({ credentials })} />
      ) : null}
      {f.mode === "credentials" ? (
        <div className="flex flex-col gap-1.5">
          <Label htmlFor={`${prefix}-vars`}>{t("fields.variables")}</Label>
          <Textarea
            code
            id={`${prefix}-vars`}
            onChange={(e) => set({ variables: e.target.value })}
            placeholder="TF_VAR_token=…"
            rows={4}
            value={f.variables}
          />
        </div>
      ) : null}
      <BindingsEditor idPrefix={prefix} onChange={(rows) => set({ rows })} rows={f.rows} ws={ws} />
      {write.isError ? (
        <p className="text-sm text-destructive" role="alert">{write.error.message}</p>
      ) : null}
      <Button disabled={!f.name.trim() || write.isPending} type="submit" variant="cta">
        {write.isPending ? t("connecting") : t("connect")}
      </Button>
    </form>
  );
}
