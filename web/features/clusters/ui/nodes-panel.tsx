"use client";

import { DataTable } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import type { UsageRow } from "../lib/api";
import { cpu, memory } from "../lib/format";
import { useClusterRead, useClustersApi } from "../lib/use-clusters";
import { ResourceTable } from "./resource-table";

function UsageTable({ rows, label }: { rows: UsageRow[]; label: string }) {
  const t = useTranslations("clusters");
  return (
    <DataTable<UsageRow>
      columns={[
        { key: "name", header: label, render: (r) => <span className="font-mono text-xs">{r.name}</span> },
        { key: "namespace", header: t("columns.namespace"), render: (r) => r.namespace ?? "—" },
        { key: "cpu", header: t("fields.cpu"), align: "right", render: (r) => cpu(r.cpu) },
        { key: "memory", header: t("fields.memory"), align: "right", render: (r) => memory(r.memory) },
      ]}
      data={rows}
      emptyLabel={t("emptyKind")}
      getRowKey={(r) => `${r.namespace ?? ""}/${r.name}`}
    />
  );
}

/** Nodes, and what nodes and pods use now when the cluster serves metrics. */
export function NodesPanel({ clusterId, namespace }: { clusterId: string; namespace?: string }) {
  const t = useTranslations("clusters");
  const api = useClustersApi();
  const { data } = useClusterRead(clusterId, ["usage", namespace], () => api.usage(clusterId, namespace));
  return (
    <div className="flex flex-col gap-6">
      <ResourceTable clusterId={clusterId} kind="nodes" />
      <section aria-label={t("usage.title")} className="flex flex-col gap-2">
        <h2 className="text-sm font-semibold text-foreground">{t("usage.title")}</h2>
        {data && !data.available ? <p className="text-sm text-muted-foreground">{t("usage.unavailable")}</p> : null}
        {data?.available ? (
          <>
            <UsageTable label={t("kinds.nodes")} rows={data.nodes} />
            <UsageTable label={t("kinds.pods")} rows={data.pods} />
          </>
        ) : null}
      </section>
    </div>
  );
}
