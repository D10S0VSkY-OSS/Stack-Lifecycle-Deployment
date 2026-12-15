"use client";

import { useState } from "react";
import { Button, Card, Input, Label, Textarea } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import { groupPermissions, usePermissions, useWorkspaceWrite, type Role } from "../lib/api";

const KEY_PATTERN = "^[a-z0-9](?:[a-z0-9-]{0,38}[a-z0-9])?$";

/** Create a custom role, edit one, or read a built-in one: permissions grouped by resource. */
export function RoleEditor({
  ws,
  role,
  onDone,
}: {
  ws: string;
  role: Role | null;
  onDone: () => void;
}) {
  const t = useTranslations("members.roles");
  const common = useTranslations("common");
  const catalogue = usePermissions(ws).data ?? [];
  const readOnly = Boolean(role?.is_system);
  const [key, setKey] = useState(role?.key ?? "");
  const [name, setName] = useState(role?.name ?? "");
  const [description, setDescription] = useState(role?.description ?? "");
  const [chosen, setChosen] = useState(new Set(role?.permissions ?? []));
  const write = useWorkspaceWrite(ws);
  const toggle = (permission: string) =>
    setChosen((now) => {
      const next = new Set(now);
      if (!next.delete(permission)) next.add(permission);
      return next;
    });
  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    const body = { name, description: description || null, permissions: [...chosen] };
    const call = role
      ? { method: "PATCH", path: `/roles/${role.id}`, body }
      : { method: "POST", path: "/roles", body: { ...body, key } };
    write.mutate(call, { onSuccess: onDone });
  };
  return (
    <Card className="flex flex-col gap-4 p-5">
      <form className="flex flex-col gap-4" onSubmit={submit}>
        <fieldset className="grid gap-3 sm:grid-cols-2" disabled={readOnly}>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="role-key">{t("key")}</Label>
            <Input
              aria-describedby="role-key-hint"
              disabled={Boolean(role)}
              id="role-key"
              onChange={(e) => setKey(e.target.value)}
              pattern={KEY_PATTERN}
              required
              value={key}
            />
            <p className="text-xs text-muted-foreground" id="role-key-hint">
              {t("keyHint")}
            </p>
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="role-name">{t("name")}</Label>
            <Input
              id="role-name"
              maxLength={80}
              onChange={(e) => setName(e.target.value)}
              required
              value={name}
            />
          </div>
          <div className="flex flex-col gap-1.5 sm:col-span-2">
            <Label htmlFor="role-description">{t("description")}</Label>
            <Textarea
              id="role-description"
              maxLength={300}
              onChange={(e) => setDescription(e.target.value)}
              rows={2}
              value={description}
            />
          </div>
        </fieldset>
        <fieldset className="flex flex-col gap-3" disabled={readOnly}>
          <legend className="sld-label mb-1">{t("permissions")}</legend>
          {readOnly ? <p className="text-sm text-muted-foreground">{t("readOnly")}</p> : null}
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {groupPermissions(catalogue).map(([resource, permissions]) => (
              <fieldset className="rounded-lg border border-border p-3" key={resource}>
                <legend className="px-1 text-sm font-semibold">{resource}</legend>
                {permissions.map((permission) => (
                  <label className="flex items-center gap-2 text-sm" key={permission}>
                    <input
                      checked={chosen.has(permission)}
                      onChange={() => toggle(permission)}
                      type="checkbox"
                    />
                    {permission.split(":")[1] ?? permission}
                  </label>
                ))}
              </fieldset>
            ))}
          </div>
        </fieldset>
        {write.isError ? (
          <p className="text-sm text-destructive" role="alert">
            {write.error.message}
          </p>
        ) : null}
        <div className="flex gap-3">
          {readOnly ? null : (
            <Button disabled={write.isPending} type="submit">
              {role ? t("save") : t("create")}
            </Button>
          )}
          <Button onClick={onDone} type="button" variant="ghost">
            {common("cancel")}
          </Button>
        </div>
      </form>
    </Card>
  );
}
