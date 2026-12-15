"use client";

import { useQuery } from "@tanstack/react-query";
import { Badge, DataTable } from "@sld/ui";
import { useGovernance } from "../lib/use-governance";
import { useTranslations } from "@/lib/i18n-client";
import { runVariant } from "../lib/policy";
import type { PolicyRun, PolicyRunResource } from "../types";

export function usePolicyRuns(policyId: number, refetchInterval?: number) {
  const { ws, api } = useGovernance();
  return useQuery({
    queryKey: ["policy-runs", policyId],
    queryFn: () => api.runs(policyId),
    enabled: Boolean(ws),
    refetchInterval,
  });
}

/** Last run of a policy, for its row in the list. */
export function LastRun({ policyId }: { policyId: number }) {
  const t = useTranslations("ops.policies");
  const { data } = usePolicyRuns(policyId, 10_000);
  const last = data?.[0];
  if (!last) return <span className="text-xs text-muted-foreground">{t("noRuns")}</span>;
  return (
    <span className="flex items-center gap-2 text-xs">
      <Badge variant={runVariant(last.status)}>{last.status}</Badge>
      <span className="font-mono text-muted-foreground">
        {last.matched_count ?? "—"} matched · {last.created_at?.slice(0, 16).replace("T", " ")}
      </span>
    </span>
  );
}

/** Resources a run matched (first 50), or the run's error. */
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
      data={resources.slice(0, 50)}
      getRowKey={(r, i) => r.id ?? i}
    />
  );
}
