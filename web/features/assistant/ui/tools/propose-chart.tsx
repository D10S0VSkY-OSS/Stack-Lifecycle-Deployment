"use client";

import { Skeleton } from "@sld/ui/skeleton";
import { tableInput } from "@/features/analytics/lib/table-input";
import { ChartBody } from "@/features/analytics/ui/chart-body";
import { AddToDashboard } from "@/features/analytics/ui/add-to-dashboard";
import { useTranslations } from "@/lib/i18n-client";
import { parseJson, ProposeChartSchema } from "../../lib/ui-tools";
import { DebugTool } from "./debug-tool";
import type { ToolProps } from "./tool-props";
import styles from "./tools.module.css";

const HEIGHT = 260;

/** A chart the assistant proposes; the person decides whether it goes to the dashboard. */
export function ProposeChart(props: ToolProps) {
  const t = useTranslations("assistant.tools");
  const proposal = parseJson(ProposeChartSchema, props.result?.text);
  if (!props.result) {
    return (
      <li className={styles.card}>
        <Skeleton height={HEIGHT} label={t("chartLoading")} />
      </li>
    );
  }
  if (props.result.error || !proposal) return <DebugTool {...props} />;
  const { spec, table } = proposal;
  const title = spec.title || t("proposedChart");
  return (
    <li className={styles.card}>
      <p className={styles.title}>{title}</p>
      {table.rows.length ? (
        <ChartBody
          input={tableInput(spec, table, title, t("otherSeries"))}
          label={title}
          height={HEIGHT}
        />
      ) : (
        <p className={styles.meta}>{t("noRows")}</p>
      )}
      <AddToDashboard spec={spec} table={table} className={styles.meta} />
    </li>
  );
}
