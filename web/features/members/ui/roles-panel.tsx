"use client";

import { useState } from "react";
import { Badge, Button, DataTable, type Column } from "@sld/ui";
import { ConfirmDialog } from "@sld/ui/confirm-dialog";
import { SldError } from "@/lib/sld";
import { useTranslations } from "@/lib/i18n-client";
import { useWorkspaceRoles, useWorkspaceWrite, type Role } from "../lib/api";
import { RoleEditor } from "./role-editor";

/** Built-in roles (read only) and the workspace's custom roles. */
export function RolesPanel({ ws }: { ws: string }) {
  const t = useTranslations("members.roles");
  const tc = useTranslations("common");
  const roles = useWorkspaceRoles(ws).data;
  const write = useWorkspaceWrite(ws);
  const [editing, setEditing] = useState<Role | "new" | null>(null);
  const [deleting, setDeleting] = useState<Role | null>(null);
  const inUse = write.error instanceof SldError && write.error.status === 409;
  const columns: Column<Role>[] = [
    {
      key: "name",
      header: t("name"),
      render: (r) => <span className="font-medium">{r.name}</span>,
    },
    {
      key: "kind",
      header: "",
      render: (r) => (
        <Badge variant={r.is_system ? "outline" : "secondary"}>
          {r.is_system ? t("system") : t("custom")}
        </Badge>
      ),
    },
    {
      key: "count",
      header: t("permissions"),
      render: (r) => t("count", { count: r.permissions.length }),
    },
    {
      key: "actions",
      header: "",
      align: "right",
      render: (r) => (
        <div className="flex justify-end gap-2">
          <Button onClick={() => setEditing(r)} size="sm" variant="outline">
            {r.is_system ? t("view", { name: r.name }) : t("edit", { name: r.name })}
          </Button>
          {r.is_system ? null : (
            <Button onClick={() => setDeleting(r)} size="sm" variant="ghost">
              {t("delete")}
            </Button>
          )}
        </div>
      ),
    },
  ];
  const remove = () =>
    deleting &&
    write.mutate(
      { method: "DELETE", path: `/roles/${deleting.id}` },
      { onSettled: () => setDeleting(null) },
    );
  return (
    <div className="flex flex-col gap-4">
      {editing ? (
        <RoleEditor
          key={editing === "new" ? "new" : editing.id}
          onDone={() => setEditing(null)}
          role={editing === "new" ? null : editing}
          ws={ws}
        />
      ) : (
        <Button className="self-start" onClick={() => setEditing("new")}>
          {t("newRole")}
        </Button>
      )}
      {write.isError ? (
        <p className="text-sm text-destructive" role="alert">
          {inUse ? t("inUse") : write.error.message}
        </p>
      ) : null}
      <DataTable columns={columns} data={roles} getRowKey={(r) => r.id} />
      <ConfirmDialog
        cancelLabel={tc("cancel")}
        confirmLabel={t("delete")}
        onCancel={() => setDeleting(null)}
        onConfirm={remove}
        open={deleting !== null}
        pending={write.isPending}
        title={t("deleteTitle", { name: deleting?.name ?? "" })}
      >
        {tc("irreversible")}
      </ConfirmDialog>
    </div>
  );
}
