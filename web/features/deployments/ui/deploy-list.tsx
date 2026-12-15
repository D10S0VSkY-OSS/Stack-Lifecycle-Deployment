"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { Badge, DataTable } from "@sld/ui";
import { OpenLogsButton } from "@/features/deploy-logs/ui/open-logs-button";
import { useTranslations } from "@/lib/i18n-client";
import { EngineBadge } from "@sld/ui/engine-badge";
import { engineOf } from "../lib/kinds";
import { StackLabel } from "@/features/stacks/ui/stack-icon-by-name";
import { scansApi } from "@/features/records/lib/scans-v2";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import type { Deployment } from "@/lib/sld";
import { STAGE_LOOK, type DeployStage } from "../lib/stage";
import { StatusDot } from "@sld/ui/progress";

interface ScanRow {
  id: number;
  squad: string;
  environment: string;
  status: string;
  fail_count: number | null;
  scanner: string;
}

/** Latest Prowler scan per (squad, environment), for the security column. */
function useSecurity() {
  const ws = useWorkspaces().current?.slug ?? "";
  const { data: scans } = useQuery({
    queryKey: ["scans", ws],
    queryFn: () => scansApi(ws).list(),
    enabled: Boolean(ws),
    refetchInterval: 60_000,
  });
  return (d: Deployment) =>
    scans?.find(
      (s) => s.scanner === "prowler" && s.squad === d.squad && s.environment === d.environment,
    );
}

/** Links to the scan it summarises; a scan that broke reads as an error, not "0 fail". */
function SecurityBadge({ scan }: { scan?: ScanRow }) {
  const t = useTranslations("deployments");
  if (!scan) return <span className="text-xs text-muted-foreground">—</span>;
  const count = scan.fail_count ?? 0;
  const broke = scan.status.toUpperCase() === "FAILED" && count === 0;
  const label = broke
    ? t("securityError")
    : count > 0
      ? t("securityFail", { count })
      : t("securityPass");
  return (
    <Link aria-label={`${t("securityOpen")}: ${label}`} href={`/scans/${scan.id}`}>
      <Badge variant={broke || count > 0 ? "destructive" : "success"}>{label}</Badge>
    </Link>
  );
}

/** The dense view: one row per deployment. */
export function DeployList({
  deploys,
  stages,
}: {
  deploys: Deployment[];
  stages: Map<number, DeployStage>;
}) {
  const t = useTranslations("deployments");
  const tc = useTranslations("clouds");
  const ts = useTranslations("stages");
  const col = useTranslations("columns");
  const securityFor = useSecurity();
  const stage = (d: Deployment) => stages.get(d.id) ?? "pending";
  return (
    <DataTable<Deployment>
      columns={[
        {
          key: "id",
          header: col("id"),
          width: "56px",
          render: (d) => <span className="font-mono text-xs">{d.id}</span>,
        },
        {
          key: "name",
          header: col("deployment"),
          render: (d) => (
            <Link
              className="font-semibold text-foreground no-underline hover:underline"
              href={`/deploys/${String(d.id)}`}
            >
              {d.name}
            </Link>
          ),
        },
        {
          key: "stage",
          header: t("state"),
          render: (d) => (
            <span className="inline-flex items-center gap-2">
              <StatusDot tone={STAGE_LOOK[stage(d)].tone} />
              {ts(stage(d))}
            </span>
          ),
        },
        { key: "stack_name", header: col("stack"), render: (d) => <StackLabel name={d.stack_name} /> },
        { key: "engine", header: tc("engineFilter"), render: (d) => <EngineBadge engine={engineOf(d)} /> },
        { key: "environment", header: col("env") },
        { key: "squad", header: t("squadFilter") },
        {
          key: "action",
          header: col("action"),
          render: (d) => (
            <Badge variant={d.action === "Destroy" ? "destructive" : "secondary"}>{d.action}</Badge>
          ),
        },
        {
          key: "security",
          header: col("security"),
          render: (d) => <SecurityBadge scan={securityFor(d)} />,
        },
        { key: "username", header: col("user") },
        {
          key: "logs",
          header: col("logs"),
          render: (d) => <OpenLogsButton deployId={d.id} name={d.name} />,
        },
      ]}
      data={deploys}
      emptyLabel={t("noMatch")}
      getRowKey={(d) => d.id}
      hoverable
    />
  );
}
