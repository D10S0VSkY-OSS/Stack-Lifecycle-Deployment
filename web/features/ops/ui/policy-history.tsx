"use client";

import { Badge, Card } from "@sld/ui";
import { LoadMore } from "@/features/shell/ui/load-more";
import { useTranslations } from "@/lib/i18n-client";
import { runVariant } from "../lib/policy";
import type { PolicyRun } from "../types";
import { RunResources, usePolicyRuns } from "./policy-runs";

function RunCard({ run }: { run: PolicyRun }) {
  const t = useTranslations("ops.policies");
  return (
    <Card className="flex flex-col gap-2 p-4">
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <Badge variant="secondary">{run.mode}</Badge>
        <Badge variant={runVariant(run.status)}>{run.status}</Badge>
        <span>{t("runSummary", { matched: run.matched_count ?? 0, acted: run.acted_count ?? 0 })}</span>
        <span className="ml-auto font-mono text-xs text-muted-foreground">
          {t("runBy", {
            when: run.created_at?.slice(0, 19).replace("T", " ") ?? "—",
            user: run.username ?? "—",
          })}
        </span>
      </div>
      <RunResources run={run} />
    </Card>
  );
}

/** Every run of a policy with what it matched (the legacy "policy runs" page). */
export function PolicyHistory({ policyId }: { policyId: number }) {
  const t = useTranslations("ops.policies");
  const { items, hasMore, loadMore } = usePolicyRuns(policyId);
  return (
    <section className="flex flex-col gap-3">
      <h2 className="text-sm font-semibold text-muted-foreground">
        {t("history", { id: policyId })}
      </h2>
      {items.length ? (
        items.map((run) => <RunCard key={run.id} run={run} />)
      ) : (
        <p className="text-sm text-muted-foreground">{t("noRuns")}</p>
      )}
      <LoadMore hasMore={hasMore} loadMore={loadMore} />
    </section>
  );
}
