"use client";

import { HubTabs } from "@/features/shell/ui/hub-tabs";
import { useState } from "react";
import { BrandSpinner } from "@/features/shell/ui/brand-spinner";
import { ListSearch, useListSearch } from "@/features/shell/ui/list-search";
import { useTranslations } from "@/lib/i18n-client";
import { useRoles } from "@/features/admin/lib/use-roles";
import { RoleFormCard } from "@/features/admin/ui/role-form";
import { RolesTable } from "@/features/admin/ui/roles-table";
import type { Role } from "@/features/admin/types";

export default function RolesPage() {
  const t = useTranslations("admin.roles");
  const { data, isLoading } = useRoles();
  const [editing, setEditing] = useState<Role | null>(null);
  const search = useListSearch(data ?? [], (r) => `${r.label} ${r.key} ${r.description ?? ""}`);
  if (isLoading) {
    return (
      <div className="flex h-64 items-center justify-center">
        <BrandSpinner size={40} />
      </div>
    );
  }
  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-xl font-bold text-foreground">{t("title")}</h1>
      <HubTabs active="roles" hub="admin" />
      <p className="text-sm text-muted-foreground">{t("intro")}</p>
      <RoleFormCard key={editing?.id ?? "new"} onDone={() => setEditing(null)} role={editing} />
      <ListSearch {...search} />
      <RolesTable onEdit={setEditing} roles={search.shown} />
    </div>
  );
}
