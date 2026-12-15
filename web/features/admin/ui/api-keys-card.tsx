"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Badge, Button, Card, Input, Label } from "@sld/ui";
import { ConfirmDialog } from "@sld/ui/confirm-dialog";
import type { ApiKey } from "@/lib/sld";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { apiKeysApi } from "../lib/api-keys-v2";
import { useTranslations } from "@/lib/i18n-client";
import { FormError } from "./form-error";

const KEYS = ["api-keys"] as const;

/** Personal API keys: the plaintext is shown once, right after creation. */
export function ApiKeysCard() {
  const t = useTranslations("admin.apiKeys");
  const qc = useQueryClient();
  const ws = useWorkspaces().current?.slug ?? "";
  const api = apiKeysApi(ws);
  const { data: keys } = useQuery({ queryKey: [...KEYS, ws], queryFn: api.list, enabled: Boolean(ws) });
  const [name, setName] = useState("");
  const [created, setCreated] = useState<ApiKey | null>(null);
  const create = useMutation({
    mutationFn: () => api.create(name),
    onSuccess: (k) => {
      setCreated(k);
      setName("");
      void qc.invalidateQueries({ queryKey: KEYS });
    },
  });
  return (
    <Card className="flex flex-col gap-3 p-5">
      <h2 className="text-sm font-semibold text-muted-foreground">{t("title")}</h2>
      <div className="flex items-end gap-3">
        <div className="flex flex-1 flex-col gap-1.5">
          <Label htmlFor="k-name">{t("name")}</Label>
          <Input id="k-name" onChange={(e) => setName(e.target.value)} placeholder="ci-pipeline" value={name} />
        </div>
        <Button disabled={!name.trim() || create.isPending} onClick={() => create.mutate()}>{t("create")}</Button>
      </div>
      {created?.api_key ? (
        <p className="rounded-md border border-terminal-accent/40 bg-surface-terminal p-3 font-mono text-xs text-terminal-text" role="status">
          {created.api_key}
          <span className="block pt-1 text-muted-foreground">{t("copyNow")}</span>
        </p>
      ) : null}
      <FormError error={create.error} />
      <KeyList keys={keys ?? []} />
    </Card>
  );
}

function KeyList({ keys }: { keys: ApiKey[] }) {
  const t = useTranslations("admin.apiKeys");
  const common = useTranslations("common");
  const qc = useQueryClient();
  const [revoking, setRevoking] = useState<ApiKey | null>(null);
  const ws = useWorkspaces().current?.slug ?? "";
  const revoke = useMutation({
    mutationFn: (k: ApiKey) => apiKeysApi(ws).revoke(k.id),
    onSuccess: () => {
      setRevoking(null);
      void qc.invalidateQueries({ queryKey: KEYS });
    },
  });
  if (!keys.length) return <p className="text-sm text-muted-foreground">{t("empty")}</p>;
  return (
    <>
    <ul className="flex flex-col gap-1 text-sm">
      {keys.map((k) => (
        <li className="flex items-center gap-3" key={k.id}>
          <span className="font-mono text-xs text-muted-foreground">{k.prefix}…</span>
          <span>{k.name}</span>
          {k.revoked ? <Badge variant="destructive">{t("revoked")}</Badge> : (
            <Button onClick={() => setRevoking(k)} size="sm" variant="ghost">{t("revoke")}</Button>
          )}
        </li>
      ))}
    </ul>
      <FormError error={revoke.error} />
      <ConfirmDialog
        cancelLabel={common("cancel")}
        confirmLabel={t("revoke")}
        onCancel={() => setRevoking(null)}
        onConfirm={() => revoking && revoke.mutate(revoking)}
        open={Boolean(revoking)}
        pending={revoke.isPending}
        title={t("revokeTitle", { name: revoking?.name })}
      >
        {t("revokeBody")} {common("irreversible")}
      </ConfirmDialog>
    </>
  );
}
