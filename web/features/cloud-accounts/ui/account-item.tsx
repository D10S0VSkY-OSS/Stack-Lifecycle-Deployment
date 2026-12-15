"use client";

import { useState } from "react";
import { Button, Card } from "@sld/ui";
import { Dialog } from "@sld/ui/dialog";
import { DeleteAction } from "@/features/ops/ui/delete-action";
import { useEnvironments, useProjects } from "@/features/onboarding/lib/api";
import { useTranslations } from "@/lib/i18n-client";
import {
  accountPath,
  accountUrl,
  useCloudAccountWrite,
  type Account,
  type Binding,
  type ProviderCard,
} from "../lib/api";
import { toBindings, toRows, type Row } from "../lib/bindings";
import { AccountStatus } from "./account-status";
import { BindingsEditor } from "./bindings-editor";
import { EditForm } from "./edit-form";
import { ScanButton } from "./scan-button";

function useScopeLabel(ws: string | undefined) {
  const t = useTranslations("cloudAccounts.bindings");
  const projects = new Map((useProjects(ws).data ?? []).map((p) => [p.id, p.name]));
  const envs = new Map((useEnvironments(ws).data ?? []).map((e) => [e.id, e.name]));
  return (b: Binding) => {
    const project = b.all_projects ? t("allProjects") : (projects.get(b.project_id ?? "") ?? t("legacyStar"));
    const env = b.environment_id ? (envs.get(b.environment_id) ?? t("unknownEnvironment")) : t("anyEnvironment");
    return `${project} · ${env}`;
  };
}

/** One account: its check, where it applies (editable), edit, check again and delete. */
export function AccountItem({ ws, account, card }: {
  ws: string | undefined;
  account: Account;
  card?: ProviderCard;
}) {
  const t = useTranslations("cloudAccounts");
  const tc = useTranslations("common");
  const label = useScopeLabel(ws);
  const write = useCloudAccountWrite(ws);
  const [rows, setRows] = useState<Row[] | null>(null);
  const [editing, setEditing] = useState(false);
  const path = (rest = "") => accountPath(account.id, rest);
  const saveBindings = () =>
    write.mutate(
      { method: "PUT", path: path("/bindings"), body: { bindings: toBindings(rows ?? []) } },
      { onSuccess: () => setRows(null) },
    );
  return (
    <Card className="flex flex-col gap-3 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="min-w-0">
          <h3 className="truncate font-semibold text-foreground">{account.name}</h3>
          <AccountStatus account={account} />
        </div>
        <div className="flex flex-wrap gap-2">
          {card?.checkable ?? account.provider !== "custom" ? (
            <Button
              aria-label={t("checkAgain", { name: account.name })}
              disabled={write.isPending || account.status === "pending"}
              onClick={() => write.mutate({ method: "POST", path: path("/checks") })}
              size="sm"
              variant="outline"
            >
              {t("check")}
            </Button>
          ) : null}
          {card ? (
            <Button
              aria-label={t("edit.open", { name: account.name })}
              onClick={() => setEditing(true)}
              size="sm"
              variant="outline"
            >
              {t("edit.short")}
            </Button>
          ) : null}
          <Button onClick={() => setRows(toRows(account.bindings))} size="sm" variant="outline">
            {t("bindings.edit")}
          </Button>
          <DeleteAction
            body={t("deleteBody", { name: account.name })}
            invalidate={[["v2", ws, "cloud-accounts"]]}
            path={accountUrl(ws ?? "", account.id)}
            title={t("deleteTitle", { name: account.name })}
          />
        </div>
      </div>
      <ul className="flex flex-col gap-2 text-xs text-muted-foreground" aria-label={t("bindings.legend")}>
        {account.bindings.length ? (
          account.bindings.map((b) => (
            <li className="flex items-center gap-2" key={b.legacy_id}>
              <span className="sld-badge sld-badge-outline">{label(b)}</span>
              {account.provider === "aws" ? (
                <ScanButton label={t("scanScope", { scope: label(b) })} legacyId={b.legacy_id} />
              ) : null}
            </li>
          ))
        ) : (
          <li>{t("bindings.none")}</li>
        )}
      </ul>
      {rows ? (
        <div className="flex flex-col gap-3">
          <BindingsEditor idPrefix={`acc-${account.id}`} onChange={setRows} rows={rows} ws={ws} />
          <div className="flex gap-2">
            <Button disabled={write.isPending} onClick={saveBindings} size="sm">{tc("save")}</Button>
            <Button onClick={() => setRows(null)} size="sm" variant="ghost">{tc("cancel")}</Button>
          </div>
        </div>
      ) : null}
      {write.isError ? <p className="text-sm text-destructive" role="alert">{write.error.message}</p> : null}
      <Dialog
        closeLabel={tc("close")}
        onClose={() => setEditing(false)}
        open={editing}
        title={t("edit.open", { name: account.name })}
      >
        {card && editing ? (
          <EditForm account={account} card={card} onDone={() => setEditing(false)} ws={ws} />
        ) : null}
      </Dialog>
    </Card>
  );
}
