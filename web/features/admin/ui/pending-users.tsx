"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Button, DataTable, Input, Label, Select } from "@sld/ui";
import type { SldUser } from "@/lib/sld";
import { useTranslations } from "@/lib/i18n-client";
import { splitList } from "../lib/forms";
import { platformApi } from "../lib/platform-api";
import { useRoleCopy } from "../lib/role-copy";
import { useRoles } from "../lib/use-roles";
import { FormError } from "./form-error";

// Same choices as the legacy approval form: never grant a custom or pending role here.
const APPROVABLE_ROLES = new Set(["developer", "admin", "owner"]);

/** Self-registered users (role "pending") waiting for a role and squads. */
export function PendingUsers({ users }: { users: SldUser[] }) {
  const t = useTranslations("admin.pending");
  const col = useTranslations("columns");
  const pending = users.filter((u) => u.role.includes("pending"));
  return (
    <DataTable<SldUser>
      columns={[
        { key: "username", header: col("user") },
        { key: "fullname", header: col("name") },
        { key: "email", header: col("email") },
        { key: "id", header: t("approve"), render: (u) => <ApproveForm user={u} /> },
      ]}
      data={pending}
      emptyLabel={t("empty")}
      getRowKey={(u) => u.id}
    />
  );
}

function ApproveForm({ user }: { user: SldUser }) {
  const t = useTranslations("admin.pending");
  const qc = useQueryClient();
  const { data: roles } = useRoles();
  const copy = useRoleCopy();
  const [role, setRole] = useState("developer");
  const [squads, setSquads] = useState("");
  const done = { onSuccess: () => void qc.invalidateQueries({ queryKey: ["users"] }) };
  const approve = useMutation({
    mutationFn: () => platformApi.approve(user.id, { role: [role], squad: splitList(squads) }),
    ...done,
  });
  const reject = useMutation({ mutationFn: () => platformApi.reject(user.id), ...done });
  const id = `p-${String(user.id)}`;
  return (
    <div className="flex flex-wrap items-end gap-2">
      <div className="flex flex-col gap-1">
        <Label htmlFor={`${id}-role`}>{t("role")}</Label>
        <Select id={`${id}-role`} onChange={(e) => setRole(e.target.value)} value={role}>
          {(roles ?? []).filter((r) => APPROVABLE_ROLES.has(r.key)).map((r) => <option key={r.key} value={r.key}>{copy(r).label}</option>)}
        </Select>
      </div>
      <div className="flex flex-col gap-1">
        <Label htmlFor={`${id}-squad`}>{t("squads")}</Label>
        <Input id={`${id}-squad`} onChange={(e) => setSquads(e.target.value)} placeholder="platform, infra" value={squads} />
      </div>
      <Button disabled={approve.isPending} onClick={() => approve.mutate()} size="sm">{t("approve")}</Button>
      <Button disabled={reject.isPending} onClick={() => reject.mutate()} size="sm" variant="ghost">{t("reject")}</Button>
      <FormError error={approve.error ?? reject.error} />
    </div>
  );
}
