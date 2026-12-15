"use client";

import { DataTable } from "@sld/ui";
import { Skeleton } from "@sld/ui/skeleton";
import { ChartNoAxesColumn } from "lucide-react";
import dynamic from "next/dynamic";
import { useIntlTag, useTranslations } from "@/lib/i18n-client";
import { cssColor, isChartColor } from "../lib/chart-color";
import type { Cell, ChartInput } from "../lib/chart-input";
import styles from "./dashboard.module.css";

const ChartView = dynamic(() => import("./chart-view"), {
  ssr: false,
  loading: () => <Skeleton height={240} />,
});

type Props = {
  input: ChartInput;
  label: string;
  height: number;
  /** A next step under "no data", e.g. asking the assistant (the overview's cards). */
  emptyHint?: string;
};

const RegionMap = dynamic(() => import("./region-map"), {
  ssr: false,
  loading: () => <Skeleton height={240} />,
});

/** No data yet: one compact line instead of an empty ring or a flat axis. */
function NoRows({ hint }: { hint?: string }) {
  const t = useTranslations("assistant.tools");
  return (
    <div className={styles.empty}>
      <span aria-hidden className={styles.emptyIcon}>
        <ChartNoAxesColumn size={18} strokeWidth={1.75} />
      </span>
      <p className={styles.emptyText}>
        <span>{t("noRows")}</span>
        {hint && <span className={styles.emptyHint}>{hint}</span>}
      </p>
    </div>
  );
}

const ownColor = (input: ChartInput) =>
  isChartColor(input.options?.color) ? input.options.color : undefined;

/** First row: [label, value, previous value?]. */
function Kpi({ input }: { input: ChartInput }) {
  const own = ownColor(input);
  const [, now, before] = (input.rows[0] ?? []) as [unknown, number, number];
  const change = before ? (now - before) / before : null;
  const tag = useIntlTag();
  const value = new Intl.NumberFormat(tag, { maximumFractionDigits: 2 });
  const delta = new Intl.NumberFormat(tag, { style: "percent", signDisplay: "exceptZero" });
  return (
    <p className={styles.kpi}>
      <span className={styles.kpiValue} style={own ? { color: cssColor(own) } : undefined}>
        {value.format(now ?? 0)}
      </span>
      {change !== null && (
        <span className={styles.kpiChange}>
          {delta.format(change)}
        </span>
      )}
    </p>
  );
}

function RowsTable({ input }: { input: ChartInput }) {
  const columns = input.columns.map((name, index) => ({
    key: name,
    header: name,
    align: input.value_columns.includes(name) ? ("right" as const) : undefined,
    render: (row: Cell[]) => String(row[index] ?? "—"),
  }));
  return <DataTable columns={columns} data={input.rows} getRowKey={(_, index) => index} />;
}

/** No rows, or only zeros: an empty ring or flat axis says nothing. */
const isEmpty = (input: ChartInput) =>
  !input.rows.some((row) => row.some((cell) => typeof cell === "number" && cell !== 0));

/** KPI and table are plain HTML; the map reads its own rows; the rest is ECharts. */
export function ChartBody({ input, label, height, emptyHint }: Props) {
  if (input.type === "map") return <RegionMap height={height} />;
  if (input.type === "kpi") return <Kpi input={input} />;
  if (input.type === "table" || input.type === "matrix") return <RowsTable input={input} />;
  if (isEmpty(input)) return <NoRows hint={emptyHint} />;
  return <ChartView input={input} label={label} height={height} />;
}
