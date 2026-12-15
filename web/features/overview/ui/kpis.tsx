"use client";

import { StatCard, type StatDelta } from "@sld/ui/stat-card";
import { inCloud } from "@/features/deployments/lib/kinds";
import { cumulative, dailyCounts, percent, weekOverWeek } from "@/features/deployments/lib/metrics";
import {
  countStages,
  useDeployStages,
  useDeployments,
  useTaskHistory,
} from "@/features/deployments/lib/use-deployments";
import { useIntlTag, useTranslations } from "@/lib/i18n-client";
import type { Deployment } from "@/lib/sld";
import { StageFunnelCard } from "./stage-funnel-card";
import styles from "./kpis.module.css";

type Translate = ReturnType<typeof useTranslations>;

/** Week-over-week change of the runs: more activity reads as good news. */
function runsDelta(dates: string[], t: Translate, tag: string): StatDelta | undefined {
  const { change } = weekOverWeek(dates);
  if (change === null) return undefined;
  const signed = new Intl.NumberFormat(tag, { maximumFractionDigits: 1, signDisplay: "always" });
  const text = `${signed.format(change)} %`;
  return {
    text,
    direction: change < 0 ? "down" : "up",
    tone: change < 0 ? "negative" : "positive",
    label: t("vsLastWeek", { delta: text }),
  };
}

function monthlyCost(deploys: Deployment[]) {
  const priced = deploys.filter((d) => typeof d.cost?.monthly === "number");
  const total = priced.reduce((sum, d) => sum + (d.cost?.monthly ?? 0), 0);
  return { total, count: priced.length, currency: priced[0]?.cost?.currency ?? "USD" };
}

/** Headline numbers plus the deployments-by-state funnel. */
export function Kpis({ cloud = "" }: { cloud?: string }) {
  const t = useTranslations("overview");
  const tag = useIntlTag();
  const NUMBER = new Intl.NumberFormat(tag, { maximumFractionDigits: 0 });
  // A provider tab narrows the deployment numbers; runs stay workspace-wide.
  const deploys = (useDeployments().data ?? []).filter(inCloud(cloud));
  const runs = (useTaskHistory().data ?? []).map((task) => task.created_at);
  const counts = countStages(useDeployStages(deploys));
  const created = deploys.map((d) => d.created_at);
  const week = weekOverWeek(created);
  const cost = monthlyCost(deploys);
  const finished = counts.deployed + counts.failed;
  const rate = percent(counts.deployed, finished);
  return (
    <div className={styles.row}>
      <StatCard
        delta={
          week.current
            ? { text: t("newThisWeek", { count: week.current }), direction: "up", tone: "positive" }
            : undefined
        }

        label={t("deployments")}
        trend={cumulative(created, 14)}
        unit={t("deploymentsUnit")}
        value={NUMBER.format(deploys.length)}
      />
      <StatCard
        delta={runsDelta(runs, t, tag)}
        label={t("runs")}
        trend={dailyCounts(runs, 14)}
        unit={t("runsUnit")}
        value={NUMBER.format(weekOverWeek(runs).current)}
      />
      <StatCard
        footnote={finished ? t("failedNote", { count: counts.failed }) : t("noRuns")}
        label={t("successRate")}
        unit={finished ? "%" : undefined}
        value={finished ? rate : "—"}
      />
      <StatCard
        footnote={t("costNote", { count: cost.count })}
        label={t("cost")}
        unit={cost.currency}
        value={NUMBER.format(cost.total)}
      />
      <StageFunnelCard counts={counts} />
    </div>
  );
}
