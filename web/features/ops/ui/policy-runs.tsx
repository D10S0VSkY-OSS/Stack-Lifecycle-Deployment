"use client";

import { Badge, DataTable } from "@sld/ui";
import { toRun, type RunV2 } from "../lib/governance-v2";
import { useGovernance } from "../lib/use-governance";
import { useInfiniteList } from "@/lib/use-infinite-list";
import { useTranslations } from "@/lib/i18n-client";
import { runVariant } from "../lib/policy";
import type { PolicyRun, PolicyRunResource } from "../types";

export function usePolicyRuns(policyId: number) {
  const { ws, api } = useGovernance();
  return useInfiniteList<RunV2, PolicyRun>(
    ["policy-runs", policyId], ws ? api.runsPath(policyId) : "", toRun, { enabled: Boolean(ws), pageSize: 10 },
  );
}

/** Newest run of a policy, for its row in the list. */
export function LastRun({ run }: { run: PolicyRun | null }) {
  const t = useTranslations("ops.policies");
  if (!run) return <span className="text-xs text-muted-foreground">{t("noRuns")}</span>;
  return (
    <span className="flex items-center gap-2 text-xs">
      <Badge variant={runVariant(run.status)}>{run.status}</Badge>
      <span className="font-mono text-muted-foreground">
        {t("runSummary", { matched: run.matched_count ?? 0, acted: run.acted_count ?? 0 })} · {run.created_at?.slice(0, 16).replace("T", " ")}
      </span>
    </span>
  );
}

/** Resources a run matched, or the run's error. */
export function RunResources({ run }: { run: PolicyRun }) {
  const t = useTranslations("ops.policies");
  if (run.summary?.error) return <p className="text-sm text-destructive">{run.summary.error}</p>;
  const resources = run.summary?.resources ?? [];
  if (!resources.length) {
    return run.status === "SUCCESS" ? <p className="text-sm text-muted-foreground">{t("noMatches")}</p> : null;
  }
  return (
    <DataTable<PolicyRunResource>
      columns={[
        { key: "id", header: t("resource"), render: (r) => <code className="text-xs">{r.id}</code> },
        { key: "type", header: t("type") },
        { key: "az", header: t("az") },
        {
          key: "tags",
          header: t("tags"),
          render: (r) => (
            <span className="flex flex-wrap gap-1">
              {Object.entries(r.tags ?? {}).map(([k, v]) => (
                <Badge key={k} variant="outline">{`${k}=${v}`}</Badge>
              ))}
            </span>
          ),
        },
      ]}
      data={resources}
      getRowKey={(r, i) => r.id ?? i}
    />
  );
}
