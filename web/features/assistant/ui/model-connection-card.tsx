"use client";

import { Badge, Button, Card, Input, Label, Textarea } from "@sld/ui";
import { ConfirmDialog } from "@sld/ui/confirm-dialog";
import { CopyText } from "@sld/ui/copy-text";
import { Listbox } from "@sld/ui/listbox";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import { FormError } from "@/features/admin/ui/form-error";
import { useIntlTag, useTranslations } from "@/lib/i18n-client";
import { useAssistantApi } from "../api";
import { CONNECTION_KINDS, type Connection, type ConnectionIn, type ConnectionKind } from "../contracts";

const KEY = ["assistant-connection"] as const;
/** What the person runs on their own computer to get the secret. */
const COMMANDS: Partial<Record<ConnectionKind, string>> = {
  claude_subscription: "claude setup-token",
  codex_subscription: "codex login",
};
const GATEWAY: ConnectionKind = "anthropic_gateway";

/** The person's own model for the assistant: connect, change or disconnect it. */
export function ModelConnectionCard() {
  const t = useTranslations("modelConnection");
  const { getConnection, ready } = useAssistantApi();
  const { data: connection, error } = useQuery({ queryKey: KEY, queryFn: getConnection, enabled: ready });
  const [editing, setEditing] = useState(false);
  const [saved, setSaved] = useState(false);
  const done = () => {
    setEditing(false);
    setSaved(true);
  };
  return (
    <Card className="flex scroll-mt-4 flex-col gap-4 p-5" id="model">
      <div className="flex flex-col gap-1">
        <h2 className="text-sm font-semibold text-muted-foreground">{t("title")}</h2>
        <p className="text-sm text-muted-foreground">{t("intro")}</p>
      </div>
      <FormError error={error} />
      {connection?.configured ? (
        <Connected
          connection={connection}
          editing={editing}
          onDeleted={() => {
            setEditing(false);
            setSaved(false);
          }}
          onEdit={() => {
            setEditing(true);
            setSaved(false);
          }}
        />
      ) : null}
      {saved && connection?.configured ? <p className="text-sm text-muted-foreground" role="status">{t("saved")}</p> : null}
      {connection && (editing || !connection.configured) ? (
        <ConnectionForm connection={connection} onCancel={() => setEditing(false)} onSaved={done} />
      ) : null}
    </Card>
  );
}

function Connected({ connection, editing, onEdit, onDeleted }: {
  connection: Connection;
  editing: boolean;
  onEdit: () => void;
  onDeleted: () => void;
}) {
  const t = useTranslations("modelConnection");
  const common = useTranslations("common");
  const tag = useIntlTag();
  const client = useQueryClient();
  const { deleteConnection } = useAssistantApi();
  const [confirming, setConfirming] = useState(false);
  const remove = useMutation({
    mutationFn: deleteConnection,
    onSettled: () => setConfirming(false),
    onSuccess: () => {
      onDeleted();
      return client.invalidateQueries({ queryKey: KEY });
    },
  });
  const date = connection.updated_at
    ? new Date(connection.updated_at).toLocaleDateString(tag, { dateStyle: "medium" })
    : "";
  const details = [connection.model, connection.base_url, t("updated", { date })].filter(Boolean);
  return (
    <div className="flex flex-wrap items-center gap-3">
      <div className="flex min-w-56 flex-1 flex-col gap-1">
        <span className="flex flex-wrap items-center gap-2 text-sm font-medium">
          {t(`kinds.${connection.kind}`)}
          <Badge variant="success">{t("connected")}</Badge>
        </span>
        <span className="text-xs text-muted-foreground [overflow-wrap:anywhere]">{details.join(" · ")}</span>
      </div>
      <div className="flex gap-2">
        {editing ? null : <Button onClick={onEdit} size="sm" variant="outline">{t("change")}</Button>}
        <Button onClick={() => setConfirming(true)} size="sm" variant="ghost">{t("delete")}</Button>
      </div>
      <FormError error={remove.error} />
      <ConfirmDialog
        cancelLabel={common("cancel")}
        confirmLabel={t("delete")}
        onCancel={() => setConfirming(false)}
        onConfirm={() => remove.mutate()}
        open={confirming}
        pending={remove.isPending}
        title={t("deleteTitle")}
      >
        {t("deleteBody")}
      </ConfirmDialog>
    </div>
  );
}

function ConnectionForm({ connection, onSaved, onCancel }: {
  connection: Connection;
  onSaved: () => void;
  onCancel: () => void;
}) {
  const t = useTranslations("modelConnection");
  const common = useTranslations("common");
  const client = useQueryClient();
  const { saveConnection } = useAssistantApi();
  const [kind, setKind] = useState<ConnectionKind>(connection.kind ?? "claude_subscription");
  const [secret, setSecret] = useState("");
  const [model, setModel] = useState(connection.model ?? "");
  const [baseUrl, setBaseUrl] = useState(connection.base_url ?? "");
  const gateway = kind === GATEWAY;
  // The API keeps the saved secret only for the same kind and URL.
  const sameUrl = !gateway || baseUrl.trim().replace(/\/+$/, "") === connection.base_url;
  const canKeep = connection.configured && kind === connection.kind && sameUrl;
  const save = useMutation({
    mutationFn: () => {
      const data: ConnectionIn = {
        kind,
        model: model.trim() || null,
        base_url: gateway ? baseUrl.trim() : null,
      };
      return saveConnection(secret.trim() ? { ...data, secret } : data);
    },
    onSuccess: (fresh) => {
      client.setQueryData(KEY, fresh);
      onSaved();
    },
  });
  const complete = (secret.trim() || canKeep) && (!gateway || (baseUrl.trim() && model.trim()));
  const pick = (next: string) => {
    setKind(next as ConnectionKind);
    setSecret("");
    setModel("");
    save.reset();
  };
  return (
    <form
      className="flex max-w-xl flex-col gap-4"
      onSubmit={(event) => {
        event.preventDefault();
        if (complete && !save.isPending) save.mutate();
      }}
    >
      <Field id="mc-kind" label={t("kind")}>
        <Listbox
          id="mc-kind"
          onChange={pick}
          options={CONNECTION_KINDS.map((value) => ({ value, label: t(`kinds.${value}`) }))}
          value={kind}
        />
      </Field>
      <KindHelp kind={kind} />
      {gateway ? (
        <Field help={t("baseUrlHelp")} id="mc-url" label={t("baseUrl")}>
          <Input
            aria-describedby="mc-url-help"
            id="mc-url"
            onChange={(e) => setBaseUrl(e.target.value)}
            placeholder="https://litellm.example.com"
            spellCheck={false}
            type="url"
            value={baseUrl}
          />
        </Field>
      ) : null}
      <Field help={t("stored")} id="mc-secret" label={t(`secret.${kind}`)}>
        <SecretInput file={kind === "codex_subscription"} keep={canKeep} onChange={setSecret} value={secret} />
      </Field>
      <Field help={gateway ? undefined : t("modelHelp")} id="mc-model" label={t(gateway ? "model" : "modelOptional")}>
        <Input
          aria-describedby={gateway ? undefined : "mc-model-help"}
          id="mc-model"
          onChange={(e) => setModel(e.target.value)}
          spellCheck={false}
          value={model}
        />
      </Field>
      <div className="flex items-center gap-2">
        <Button disabled={!complete || save.isPending} type="submit">
          {save.isPending ? common("saving") : t("connect")}
        </Button>
        {connection.configured ? <Button onClick={onCancel} type="button" variant="ghost">{common("cancel")}</Button> : null}
      </div>
      <FormError error={save.error} />
    </form>
  );
}

/** How to get the secret, and whose the subscription is. */
function KindHelp({ kind }: { kind: ConnectionKind }) {
  const t = useTranslations("modelConnection");
  const common = useTranslations("common");
  const command = COMMANDS[kind];
  return (
    <div className="flex flex-col gap-2 text-sm">
      <p>{t(`help.${kind}`)}</p>
      {command ? (
        <CopyText copiedLabel={common("copied")} label={common("copy")} value={command}>
          <code className="rounded-sm bg-muted px-2 py-1 font-mono text-xs">{command}</code>
        </CopyText>
      ) : null}
      {kind.endsWith("_subscription") ? <p className="text-xs text-muted-foreground">{t("terms")}</p> : null}
    </div>
  );
}

/** Write-only: it starts empty, the API never gives the saved one back. */
function SecretInput({ file, keep, value, onChange }: {
  file: boolean;
  keep: boolean;
  value: string;
  onChange: (value: string) => void;
}) {
  const t = useTranslations("modelConnection");
  const shared = {
    "aria-describedby": "mc-secret-help",
    autoComplete: "off",
    id: "mc-secret",
    placeholder: keep ? t("keep") : undefined,
    spellCheck: false,
    value,
  };
  return file ? (
    <Textarea {...shared} code onChange={(e) => onChange(e.target.value)} rows={4} />
  ) : (
    <Input {...shared} onChange={(e) => onChange(e.target.value)} type="password" />
  );
}

function Field({ id, label, help, children }: { id: string; label: string; help?: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor={id}>{label}</Label>
      {children}
      {help ? <span className="text-xs text-muted-foreground" id={`${id}-help`}>{help}</span> : null}
    </div>
  );
}
