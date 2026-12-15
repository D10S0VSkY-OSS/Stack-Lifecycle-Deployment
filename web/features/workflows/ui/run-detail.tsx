"use client";

import { useWorkflowsApi } from "../lib/use-workflows-api";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { Card } from "@sld/ui";
import { BrandSpinner } from "@/features/shell/ui/brand-spinner";
import { useTranslations } from "@/lib/i18n-client";
import { listDeployments } from "@/features/deployments/lib/v2";
import { scansApi } from "@/features/records/lib/scans-v2";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { runKey } from "../lib/queries";
import { runTotals } from "../lib/run-summary";
import { FINISHED } from "../types";
import { RunCard } from "./run-card";
import { RunNodesTable } from "./run-nodes-table";
import { RunGraph } from "./run/run-graph";

function Stat({ label, value }: { label: string; value: string | number }) {
  return (
    <Card className="flex flex-col gap-1 p-4">
      <span className="text-xs text-muted-foreground">{label}</span>
      <span className="text-lg font-semibold">{value}</span>
    </Card>
  );
}

function useRunData(id: string) {
  const workflowsApi = useWorkflowsApi();
  const run = useQuery({
    queryKey: runKey(id),
    queryFn: () => workflowsApi.run(id),
    refetchInterval: (q) => (q.state.data && FINISHED.includes(q.state.data.status) ? false : 5_000),
  });
  const ws = useWorkspaces().current?.slug ?? "";
  const deploys = useQuery({
    queryKey: ["deployments", ws, { workflow_run: id }],
    queryFn: () => listDeployments(ws, { workflow_run: id }),
    enabled: Boolean(ws),
  });
  const scans = useQuery({ queryKey: ["scans", ws], queryFn: () => scansApi(ws).list(), enabled: Boolean(ws) });
  return { run, deploys: deploys.data ?? [], totals: runTotals(deploys.data ?? [], scans.data ?? []) };
}

/** One workflow run: totals, nodes with their deployments and run controls. */
export function RunDetail({ id }: { id: string }) {
  const t = useTranslations("workflows");
  const { run, deploys, totals } = useRunData(id);
  if (run.isLoading) return <div className="flex h-64 items-center justify-center"><BrandSpinner size={40} /></div>;
  if (!run.data) return <p className="text-muted-foreground">{t("notFound")}</p>;
  return (
    <div className="flex flex-col gap-4">
      <Link className="text-sm text-primary no-underline hover:underline" href="/workflows">← {t("back")}</Link>
      <RunCard linked={false} run={run.data} />
      <section aria-label={t("runGraph")}>
        <RunGraph run={run.data} />
      </section>
      <div className="grid gap-3 sm:grid-cols-3">
        <Stat label={t("nodes")} value={run.data.nodes.length} />
        <Stat label={t("monthlyCost")} value={totals.cost ? `${totals.cost.toFixed(2)} ${totals.currency}` : "—"} />
        <Stat label={t("securityIssues")} value={totals.issues} />
      </div>
      <RunNodesTable deploys={deploys} nodes={run.data.nodes} />
    </div>
  );
}
