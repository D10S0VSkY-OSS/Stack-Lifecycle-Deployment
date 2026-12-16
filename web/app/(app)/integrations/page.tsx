"use client";

import { useState } from "react";
import { INTEGRATION_NAMES, IntegrationMark } from "@/features/admin/ui/integration-mark";
import { Badge, DataTable } from "@sld/ui";
import { HubTabs } from "@/features/shell/ui/hub-tabs";
import { BrandSpinner } from "@/features/shell/ui/brand-spinner";
import { ListSearch, useListSearch } from "@/features/shell/ui/list-search";
import { useIntegrations } from "@/features/admin/lib/use-integrations";
import { useTranslations } from "@/lib/i18n-client";
import { IntegrationActions } from "@/features/admin/ui/integration-actions";
import { IntegrationFormCard } from "@/features/admin/ui/integration-form";
import type { Integration } from "@/features/admin/types";

export default function IntegrationsPage() {
  const t = useTranslations("admin.integrations");
  const col = useTranslations("columns");
  const { data, isLoading } = useIntegrations();
  const [editing, setEditing] = useState<Integration | null>(null);
  const search = useListSearch(data ?? [], (i) => [i.name, i.provider, i.base_url, ...i.squad].join(" "));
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
      <HubTabs active="integrations" hub="integrations" />
      <IntegrationFormCard integration={editing} key={editing?.id ?? "new"} onDone={() => setEditing(null)} />
      <ListSearch {...search} />
      <DataTable<Integration>
        columns={[
          { key: "id", header: col("id"), width: "48px" },
          { key: "name", header: t("name") },
          { key: "provider", header: t("provider"), render: (i) => (
            <span className="inline-flex items-center gap-2">
              <IntegrationMark provider={i.provider} />
              {INTEGRATION_NAMES[i.provider] ?? i.provider}
            </span>
          ) },
          { key: "base_url", header: t("url"), render: (i) => <span className="font-mono text-xs text-muted-foreground">{i.base_url ?? "—"}</span> },
          { key: "squad", header: t("squads"), render: (i) => <span className="font-mono text-xs">{i.squad.join(", ") || "—"}</span> },
          {
            key: "has_token", header: t("token"),
            render: (i) => <Badge variant={i.has_token ? "default" : "destructive"}>{i.has_token ? t("tokenSet") : t("tokenMissing")}</Badge>,
          },
          { key: "id", header: "", align: "right", render: (i) => <IntegrationActions integration={i} onEdit={() => setEditing(i)} /> },
        ]}
        data={search.shown}
        emptyLabel={t("empty")}
        getRowKey={(i) => i.id}
        hoverable
      />
    </div>
  );
}
