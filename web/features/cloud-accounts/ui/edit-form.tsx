"use client";

import { useState } from "react";
import { Button, Input, Label, Textarea } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import { accountPath, useCloudAccountWrite, type Account, type ProviderCard } from "../lib/api";
import { toEditValues, toUpdate, type EditValues } from "../lib/form";
import { CredentialFields, SettingFields } from "./provider-fields";

/** Rename, change settings or rotate credentials; secrets are write-only (blank = keep). */
export function EditForm({ ws, card, account, onDone }: {
  ws: string | undefined;
  card: ProviderCard;
  account: Account;
  onDone: () => void;
}) {
  const t = useTranslations("cloudAccounts");
  const tc = useTranslations("common");
  const [f, setF] = useState<EditValues>(() => toEditValues(account));
  const set = (patch: Partial<EditValues>) => setF((v) => ({ ...v, ...patch }));
  const write = useCloudAccountWrite(ws);
  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    write.mutate(
      { method: "PATCH", path: accountPath(account.id), body: toUpdate(account, f) },
      { onSuccess: onDone },
    );
  };
  const prefix = `edit-${account.id}`;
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
      {card.key === "aws" ? (
        <div className="flex flex-col gap-1.5">
          <Label htmlFor={`${prefix}-region`}>{t("fields.region")}</Label>
          <Input id={`${prefix}-region`} onChange={(e) => set({ region: e.target.value })} value={f.region} />
        </div>
      ) : null}
      <SettingFields card={card} prefix={prefix} values={f.settings} onChange={(settings) => set({ settings })} />
      {account.mode === "credentials" ? (
        <>
          <p className="text-xs text-muted-foreground">{t("edit.secretsHint")}</p>
          <CredentialFields
            card={card}
            hints={account.credential_hints}
            onChange={(credentials) => set({ credentials })}
            prefix={prefix}
            values={f.credentials}
          />
          <div className="flex flex-col gap-1.5">
            <Label htmlFor={`${prefix}-vars`}>{t("fields.variables")}</Label>
            <Textarea
              aria-describedby={`${prefix}-vars-hint`}
              code
              id={`${prefix}-vars`}
              onChange={(e) => set({ variables: e.target.value })}
              rows={4}
              value={f.variables}
            />
            <p className="text-xs text-muted-foreground" id={`${prefix}-vars-hint`}>
              {account.variable_names.length
                ? t("edit.variablesKept", { names: account.variable_names.join(", ") })
                : t("edit.variablesNone")}
            </p>
          </div>
        </>
      ) : null}
      {write.isError ? <p className="text-sm text-destructive" role="alert">{write.error.message}</p> : null}
      <div className="flex gap-2">
        <Button disabled={!f.name.trim() || write.isPending} type="submit" variant="cta">
          {tc("save")}
        </Button>
        <Button onClick={onDone} type="button" variant="ghost">{tc("cancel")}</Button>
      </div>
    </form>
  );
}
