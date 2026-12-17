"use client";

import { HubTabs } from "@/features/shell/ui/hub-tabs";
import { useTranslations } from "@/lib/i18n-client";
import Link from "next/link";
import { Badge, DataTable } from "@sld/ui";
import { BrandSpinner } from "@/features/shell/ui/brand-spinner";
import { ListSearch, useListSearch } from "@/features/shell/ui/list-search";
import { DeleteScanButton } from "@/features/records/ui/delete-scan-button";
import { LaunchScansCard } from "@/features/records/ui/launch-scans-card";
import type { ScanResult } from "@/features/records/types";
import { usePermissions } from "@/features/workspaces/lib/use-permissions";
import { scanKind } from "@/features/records/lib/scan-model";
import { scansApi, toScan, type ScanV2 } from "@/features/records/lib/scans-v2";
import { useProjectSlugs } from "@/features/workspaces/lib/use-project-slugs";
import { useInfiniteList } from "@/lib/use-infinite-list";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";

const STATUS_VARIANT: Record<string, "default" | "secondary" | "destructive"> = {
  SUCCESS: "default",
  PASS: "default",
  RUNNING: "secondary",
  PENDING: "secondary",
  FAILED: "destructive",
  FAIL: "destructive",
};

const SCAN_FIELDS = [
  "id",
  "provider",
  "target",
  "squad",
  "environment",
  "status",
  "pass_count",
  "fail_count",
];

export default function ScansPage() {
  const ta = useTranslations("assistant.ask.subjects");
  const tp = useTranslations("projectTerm");
  const col = useTranslations("columns");
  const copy = useTranslations("screens.scans");
  const kind = useTranslations("records.scans");
  const kindOf = (s: ScanResult) => kind(scanKind(s));
  const ws = useWorkspaces().current?.slug ?? "";
  const slugs = useProjectSlugs(ws);
  const list = useInfiniteList<ScanV2, ScanResult>(
    ["scans", "pages", ws], ws ? scansApi(ws).listPath() : "", (s) => toScan(s, slugs),
    { enabled: Boolean(ws), refetchInterval: 15_000 },
  );
  const can = usePermissions();
  const search = useListSearch(list.items, (s) =>
    [s.provider, kindOf(s), s.target, s.squad, s.environment, s.status].join(" "),
  );

  if (list.isLoading) {
    return (
      <div className="flex h-64 items-center justify-center">
        <BrandSpinner size={40} />
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-xl font-bold text-foreground">{copy("title")}</h1>
      </div>
      <HubTabs active="scans" hub="security" />
      {can({ permission: "scans:run" }) ? <LaunchScansCard /> : null}
      <ListSearch {...search} />
      <DataTable<ScanResult>
        columns={[
          { key: "id", header: col("id"), width: "48px" },
          {
            key: "scanner",
            header: col("scannerTarget"),
            render: (s) => (
              <Link className="no-underline" href={`/scans/${String(s.id)}`}>
                <span className="font-medium text-primary">{kindOf(s)}</span>
                <span className="block font-mono text-xs text-muted-foreground">
                  {s.provider}
                  {s.account_id ? ` · ${copy("accountRef", { id: s.account_id })}` : ""}
                  {s.target ? ` · ${s.target}` : ""}
                </span>
              </Link>
            ),
          },
          { key: "squad", header: tp("label") },
          { key: "environment", header: col("environment") },
          {
            key: "status",
            header: col("status"),
            render: (s) => (
              <Badge variant={STATUS_VARIANT[s.status.toUpperCase()] ?? "secondary"}>
                {s.status}
              </Badge>
            ),
          },
          {
            key: "fail_count",
            header: col("passFail"),
            render: (s) => (
              <span className="font-mono text-xs">
                <span className="text-terminal-accent">{s.pass_count ?? 0}</span>
                {" / "}
                <span className={s.fail_count ? "text-destructive" : ""}>{s.fail_count ?? 0}</span>
              </span>
            ),
          },
          {
            key: "id",
            header: "",
            align: "right",
            render: (s) => (can({ permission: "scans:run" }) ? <DeleteScanButton id={s.id} /> : null),
          },
        ]}
        data={search.shown}
        emptyLabel={copy("empty")}
        getRowKey={(s) => s.id}
        hasMore={list.hasMore}
        onEndReached={list.loadMore}
        hoverable
      />
    </div>
  );
}
