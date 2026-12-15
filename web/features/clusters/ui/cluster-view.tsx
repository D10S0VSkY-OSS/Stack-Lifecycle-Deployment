"use client";

import { useId, useState } from "react";
import { Button, Label, Select, Tabs, TabsContent, TabsList, TabsTrigger } from "@sld/ui";
import { useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "@/lib/i18n-client";
import { useClusterRead, useClustersApi } from "../lib/use-clusters";
import { AddonsPanel } from "./addons-panel";
import { ApplyPanel } from "./apply-panel";
import { HelmPanel } from "./helm-panel";
import { NodesPanel } from "./nodes-panel";
import { PodActions } from "./pod-actions";
import { ResourceTable } from "./resource-table";
import { WorkloadActions } from "./workload-actions";

const TABS = ["workloads", "pods", "network", "addons", "helm", "events", "config", "nodes", "apply"] as const;
const TAB_KINDS: Partial<Record<(typeof TABS)[number], string[]>> = {
  workloads: ["deployments", "statefulsets", "daemonsets", "jobs", "cronjobs"],
  network: ["services", "ingresses", "ingressclasses", "gateways", "httproutes"],
  events: ["events"],
  config: ["configmaps", "secrets"],
};
const SCALABLE = new Set(["deployments", "statefulsets"]);

/** One cluster: its version, a namespace filter and a tab per area. */
type Props = { clusterId: string; canOperate: boolean; canApply: boolean };

export function ClusterView({ clusterId, canOperate, canApply }: Props) {
  const t = useTranslations("clusters");
  const common = useTranslations("common");
  const api = useClustersApi();
  const qc = useQueryClient();
  const nsId = useId();
  const [namespace, setNamespace] = useState("");
  const info = useClusterRead(clusterId, ["info"], () => api.info(clusterId));
  const ns = namespace || undefined;
  if (info.error) return <p className="text-sm text-destructive" role="alert">{t("unreachable", { message: info.error.message })}</p>;
  const tables = (kinds: string[]) =>
    kinds.map((kind) => (
      <ResourceTable
        actions={canOperate && SCALABLE.has(kind) ? (row) => <WorkloadActions clusterId={clusterId} kind={kind} row={row} /> : undefined}
        clusterId={clusterId}
        key={kind}
        kind={kind}
        namespace={ns}
      />
    ));
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-muted-foreground">
          {info.data ? t("info", { version: info.data.version ?? "?", nodes: info.data.nodes }) : common("loading")}
        </p>
        <span className="flex items-center gap-2">
          <Label htmlFor={nsId}>{t("namespace")}</Label>
          <Select id={nsId} onChange={(e) => setNamespace(e.target.value)} value={namespace}>
            <option value="">{t("allNamespaces")}</option>
            {info.data?.namespaces.map((n) => <option key={n} value={n}>{n}</option>)}
          </Select>
          <Button onClick={() => void qc.invalidateQueries({ queryKey: ["cluster"] })} size="sm" variant="outline">{t("refresh")}</Button>
        </span>
      </div>
      <Tabs defaultValue="workloads">
        <TabsList>
          {TABS.filter((tab) => tab !== "apply" || canApply).map((tab) => <TabsTrigger key={tab} value={tab}>{t(`tabs.${tab}`)}</TabsTrigger>)}
        </TabsList>
        {(["workloads", "network", "events", "config"] as const).map((tab) => (
          <TabsContent className="flex flex-col gap-6 pt-3" key={tab} value={tab}>{tables(TAB_KINDS[tab] ?? [])}</TabsContent>
        ))}
        <TabsContent className="pt-3" value="pods">
          <ResourceTable actions={(row) => <PodActions canExec={canApply} canOperate={canOperate} clusterId={clusterId} row={row} />} clusterId={clusterId} kind="pods" namespace={ns} />
        </TabsContent>
        <TabsContent className="pt-3" value="addons"><AddonsPanel clusterId={clusterId} namespace={ns} /></TabsContent>
        <TabsContent className="pt-3" value="helm"><HelmPanel clusterId={clusterId} namespace={ns} /></TabsContent>
        <TabsContent className="pt-3" value="nodes"><NodesPanel clusterId={clusterId} namespace={ns} /></TabsContent>
        {canApply ? <TabsContent className="pt-3" value="apply"><ApplyPanel clusterId={clusterId} /></TabsContent> : null}
      </Tabs>
    </div>
  );
}
