"use client";

import { HubTabs } from "@/features/shell/ui/hub-tabs";
import { Button, DataTable } from "@sld/ui";
import { BrandSpinner } from "@/features/shell/ui/brand-spinner";
import { ListSearch, useListSearch } from "@/features/shell/ui/list-search";
import { exportCsv } from "@/lib/csv";
import { useTranslations } from "@/lib/i18n-client";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { pathKey } from "@/lib/path-id";
import type { ActivityEntry } from "@/lib/sld";
import { useInfiniteList } from "@/lib/use-infinite-list";

export default function ActivityPage() {
  const t = useTranslations("records.activity");
  const common = useTranslations("common");
  const ws = useWorkspaces().current?.slug ?? "";
  const list = useInfiniteList<ActivityEntry>(
    ["activity", ws], `/api/v2/workspaces/${pathKey(ws)}/activity`, (a) => a, { enabled: Boolean(ws) },
  );
  const { items: data, isLoading } = list;
  const search = useListSearch(data ?? [], (a) => `${a.username} ${a.action} ${a.created_at ?? ""}`);

  if (isLoading) {
    return <div className="flex h-64 items-center justify-center"><BrandSpinner size={40} /></div>;
  }

  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-bold text-foreground">{t("title")}</h1>
        <Button onClick={() => exportCsv("activity.csv", data ?? [])} size="sm" variant="ghost">
          {common("exportCsv")}
        </Button>
      </div>
      <HubTabs active="activity" hub="admin" />
      <ListSearch {...search} />
      <DataTable<ActivityEntry>
        columns={[
          {
            key: "created_at",
            header: t("when"),
            width: "180px",
            render: (a) => (
              <span className="font-mono text-xs">{a.created_at?.slice(0, 19).replace("T", " ")}</span>
            ),
          },
          { key: "username", header: t("user"), width: "120px" },
          { key: "action", header: t("action") },
        ]}
        data={search.shown}
        emptyLabel={t("empty")}
        getRowKey={(a, i) => a.id ?? i}
        hasMore={list.hasMore}
        onEndReached={list.loadMore}
        hoverable
      />
    </div>
  );
}
