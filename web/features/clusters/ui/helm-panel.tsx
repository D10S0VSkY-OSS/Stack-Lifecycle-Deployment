"use client";

import Link from "next/link";
import { Badge, DataTable } from "@sld/ui";
import { useDeployments } from "@/features/deployments/lib/use-deployments";
import { useTranslations } from "@/lib/i18n-client";
import type { HelmRelease } from "../lib/api";
import { age } from "../lib/format";
import { useClusterRead, useClustersApi } from "../lib/use-clusters";

/** Helm releases, read from the cluster (the latest revision of each). SLD deploys charts
 *  from a stack (a git repository or a chart repository), never from here. */
export function HelmPanel({ clusterId, namespace }: { clusterId: string; namespace?: string }) {
  const t = useTranslations("clusters");
  const api = useClustersApi();
  const { data, error } = useClusterRead(clusterId, ["helm", namespace], () => api.helm(clusterId, namespace));
  const deployments = useDeployments().data ?? [];
  const source = (r: HelmRelease) => {
    const found = r.deployment ? deployments.find((d) => d.name === r.deployment) : undefined;
    if (found) return <Link className="underline underline-offset-4" href={`/deploys/${found.id}`}>{found.name}</Link>;
    return <span className="text-muted-foreground">{r.deployment ?? t("helm.outsideSld")}</span>;
  };
  return (
    <div className="flex flex-col gap-2">
      <div className="flex justify-end">
        <Link className="text-sm underline underline-offset-4" href="/stacks">{t("helm.deployChart")}</Link>
      </div>
      {error ? <p className="text-sm text-destructive" role="alert">{error.message}</p> : null}
      <DataTable<HelmRelease>
        columns={[
          { key: "name", header: t("helm.release"), render: (r) => <span className="font-mono text-xs">{r.name}</span> },
          { key: "namespace", header: t("columns.namespace") },
          { key: "chart", header: t("helm.chart") },
          { key: "app_version", header: t("helm.appVersion") },
          { key: "revision", header: t("helm.revision") },
          {
            key: "status", header: t("helm.status"),
            render: (r) => <Badge variant={r.status === "deployed" ? "default" : "destructive"}>{r.status ?? "—"}</Badge>,
          },
          { key: "updated", header: t("helm.updated"), render: (r) => age(r.updated) },
          { key: "deployment", header: t("helm.source"), render: source },
        ]}
        data={data}
        emptyLabel={t("helm.empty")}
        getRowKey={(r) => `${r.namespace}/${r.name}`}
        hoverable
      />
    </div>
  );
}
