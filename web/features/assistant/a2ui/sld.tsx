"use client";

import { createComponentImplementation } from "@a2ui/react";
import { Badge, Card, DataTable } from "@sld/ui";
import Link from "next/link";
// The A2UI core validates with zod 3; zod 4 ships that API under `zod/v3`.
import { z } from "zod/v3";
import { tableInput } from "@/features/analytics/lib/table-input";
import { AddToDashboard } from "@/features/analytics/ui/add-to-dashboard";
import { ChartBody } from "@/features/analytics/ui/chart-body";
import { OpenLogsButton } from "@/features/deploy-logs/ui/open-logs-button";
import { useTranslations } from "@/lib/i18n-client";
import { ProposeChartSchema } from "../lib/ui-tools";
import styles from "./a2ui.module.css";
import {
  ChartApi,
  DataTableApi,
  DeploymentCardApi,
  type DeploymentCardShape,
  KpiApi,
  LogExcerptApi,
  type LogExcerptShape,
  PlanSummaryApi,
  type PlanSummaryShape,
  StackCardApi,
  type StackCardShape,
} from "./sld-schemas";

type Props<T> = { props: T };
const tone = (state = "") =>
  state === "SUCCESS"
    ? "default"
    : /FAIL|ERROR/.test(state)
      ? "destructive"
      : "secondary";

export const A2uiChart = createComponentImplementation(
  ChartApi,
  ({ props }) => {
    const t = useTranslations("assistant.tools");
    const parsed = ProposeChartSchema.safeParse(
      (props as { chart?: unknown }).chart,
    );
    if (!parsed.success)
      return <p className={styles.caption}>{t("chartMissing")}</p>;
    const { spec, table } = parsed.data;
    const title = spec.title || t("proposedChart");
    return (
      <figure className={styles.figure}>
        <figcaption className={styles.text}>{title}</figcaption>
        <ChartBody
          input={tableInput(spec, table, title, t("otherSeries"))}
          label={title}
          height={220}
        />
        <AddToDashboard spec={spec} table={table} className={styles.caption} />
      </figure>
    );
  },
);

type Row = Record<string, unknown>;
type Column = { key: string; header: string; numeric?: boolean };
const cell = (value: unknown) =>
  typeof value === "string" || typeof value === "number" ? String(value) : "";

export const A2uiDataTable = createComponentImplementation(
  DataTableApi,
  (view) => {
    const props = view.props as {
      caption?: string;
      columns: Column[];
      rows?: unknown;
    };
    const rows = Array.isArray(props.rows) ? (props.rows as Row[]) : [];
    const columns = props.columns.map((column) => ({
      key: column.key,
      header: column.header,
      align: column.numeric ? ("right" as const) : undefined,
      render: (row: Row) => cell(row[column.key]),
    }));
    return (
      <figure className={styles.table} aria-label={props.caption}>
        <DataTable
          columns={columns}
          data={rows}
          getRowKey={(_, index) => index}
        />
      </figure>
    );
  },
);

export const A2uiKpi = createComponentImplementation(KpiApi, (view) => {
  const { label, value, footer } = view.props as {
    label?: string;
    value?: string;
    footer?: string;
  };
  return (
    <Card className={styles.card}>
      <p className={styles.caption}>{label}</p>
      <p className={styles.kpi}>{value}</p>
      {footer && <p className={styles.caption}>{footer}</p>}
    </Card>
  );
});

type Deploy = z.infer<z.ZodObject<typeof DeploymentCardShape>>;

export const A2uiDeploymentCard = createComponentImplementation(
  DeploymentCardApi,
  (view) => {
    const d = (view as Props<Deploy>).props;
    const t = useTranslations("assistant.a2ui");
    return (
      <Card className={styles.card}>
        <div className={styles.head}>
          <strong>{d.name}</strong>
          {d.state && <Badge variant={tone(d.state)}>{d.state}</Badge>}
        </div>
        <p className={styles.caption}>
          {[d.action, d.stack, d.environment, d.squad]
            .filter(Boolean)
            .join(" · ")}
        </p>
        <div className={styles.head}>
          <Link href={`/deploys/${d.deploy_id}`}>{t("open")}</Link>
          <OpenLogsButton deployId={d.deploy_id} name={d.name} />
        </div>
      </Card>
    );
  },
);

type Plan = z.infer<z.ZodObject<typeof PlanSummaryShape>>;

export const A2uiPlanSummary = createComponentImplementation(
  PlanSummaryApi,
  (view) => {
    const plan = (view as Props<Plan>).props;
    const t = useTranslations("assistant.a2ui");
    return (
      <Card className={styles.card}>
        <p className={styles.text}>{plan.title ?? t("planSummary")}</p>
        <div className={styles.head}>
          <Badge>
            +{plan.add} {t("add")}
          </Badge>
          <Badge variant="outline">
            ~{plan.change} {t("change")}
          </Badge>
          <Badge variant="destructive">
            -{plan.destroy} {t("destroy")}
          </Badge>
        </div>
        {plan.resources?.length ? (
          <ul className={styles.resources}>
            {plan.resources.map((r) => (
              <li key={r.address}>
                <code>{r.action}</code> {r.address}
              </li>
            ))}
          </ul>
        ) : null}
      </Card>
    );
  },
);

type StackProps = z.infer<z.ZodObject<typeof StackCardShape>>;

export const A2uiStackCard = createComponentImplementation(
  StackCardApi,
  (view) => {
    const s = (view as Props<StackProps>).props;
    return (
      <Card className={styles.card}>
        <div className={styles.head}>
          <strong>{s.name}</strong>
          <Badge variant="outline">{s.iac_type}</Badge>
        </div>
        {s.description && <p className={styles.text}>{s.description}</p>}
        <p className={styles.caption}>
          {[s.git_repo, s.branch, s.tf_version].filter(Boolean).join(" · ")}
        </p>
      </Card>
    );
  },
);

type Log = z.infer<z.ZodObject<typeof LogExcerptShape>>;

export const A2uiLogExcerpt = createComponentImplementation(
  LogExcerptApi,
  (view) => {
    const log = (view as Props<Log>).props;
    const t = useTranslations("assistant.a2ui");
    return (
      <figure className={styles.figure}>
        <figcaption className={styles.head}>
          <span className={styles.text}>{log.title ?? t("logExcerpt")}</span>
          {log.state && <Badge variant={tone(log.state)}>{log.state}</Badge>}
        </figcaption>
        <pre className={styles.log}>{log.lines.join("\n")}</pre>
      </figure>
    );
  },
);
