"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Badge, Button, DataTable } from "@sld/ui";
import { ConfirmDialog } from "@sld/ui/confirm-dialog";
import { useTranslations } from "@/lib/i18n-client";
import { useRoleCopy } from "../lib/role-copy";
import { platformApi } from "../lib/platform-api";
import { ROLES_KEY } from "../lib/use-roles";
import type { Role } from "../types";
import { FormError } from "./form-error";

/** Role catalogue; built-in roles are read-only, custom ones can be edited and deleted. */
export function RolesTable({ roles, onEdit }: { roles: Role[]; onEdit: (r: Role) => void }) {
  const t = useTranslations("admin.roles");
  const common = useTranslations("common");
  const qc = useQueryClient();
  const [deleting, setDeleting] = useState<Role | null>(null);
  const remove = useMutation({
    mutationFn: (r: Role) => platformApi.deleteRole(r.id),
    onSuccess: () => {
      setDeleting(null);
      void qc.invalidateQueries({ queryKey: ROLES_KEY });
    },
  });
  return (
    <>
      <DataTable<Role>
        columns={[
          { key: "label", header: t("role"), render: (r) => <RoleName role={r} /> },
          { key: "capabilities", header: t("capabilities"), render: (r) => <Caps caps={r.capabilities} /> },
          { key: "builtin", header: t("kind"), render: (r) => <Badge variant={r.builtin ? "secondary" : "default"}>{r.builtin ? t("builtin") : t("custom")}</Badge> },
          {
            key: "id", header: "", align: "right",
            render: (r) => (
              <span className="flex justify-end gap-2">
                {r.builtin ? null : <Button onClick={() => onEdit(r)} size="sm" variant="outline">{common("edit")}</Button>}
                {r.builtin ? null : <Button onClick={() => setDeleting(r)} size="sm" variant="ghost">{common("delete")}</Button>}
              </span>
            ),
          },
        ]}
        data={roles}
        emptyLabel={t("empty")}
        getRowKey={(r) => r.id}
        hoverable
      />
      <FormError error={remove.error} />
      <ConfirmDialog
        cancelLabel={common("cancel")}
        confirmLabel={common("delete")}
        onCancel={() => setDeleting(null)}
        onConfirm={() => deleting && remove.mutate(deleting)}
        open={Boolean(deleting)}
        pending={remove.isPending}
        title={t("deleteTitle", { key: deleting?.key })}
      >
        {t("deleteBody")} {common("irreversible")}
      </ConfirmDialog>
    </>
  );
}

function RoleName({ role }: { role: Role }) {
  const copy = useRoleCopy()(role);
  return (
    <span className="flex flex-col gap-1">
      <span className="flex flex-wrap items-center gap-2">
        <span className="font-medium">{copy.label}</span>
        <Badge className="font-mono text-muted-foreground" variant="outline">{role.key}</Badge>
      </span>
      {copy.description ? <span className="text-xs text-muted-foreground">{copy.description}</span> : null}
    </span>
  );
}

function Caps({ caps }: { caps: string[] }) {
  const t = useTranslations("admin.roles.caps");
  return (
    <span className="flex flex-wrap gap-1">
      {caps.map((c) => <Badge key={c} title={c} variant="secondary">{t(c)}</Badge>)}
    </span>
  );
}
