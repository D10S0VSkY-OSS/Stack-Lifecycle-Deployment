"use client";

import Link from "next/link";
import { Badge, DataTable, Switch } from "@sld/ui";
import { useQuery } from "@tanstack/react-query";
import { useCloudAccounts } from "@/features/cloud-accounts/lib/api";
import { EmptyState } from "@sld/ui/empty-state";
import { CalendarClock } from "lucide-react";
import { useDeployments } from "@/features/deployments/lib/use-deployments";
import { useTranslations, useIntlTag } from "@/lib/i18n-client";
import type { ScheduleV2 } from "@/lib/sld";
import { useGovernance } from "../lib/use-governance";
import { exactLabel, utcIso, whenLabel } from "../lib/when";
import { useDescribe } from "./schedule-builder";
import { ScheduleActions } from "./schedule-actions";

type Variant = "secondary" | "destructive" | "success" | "outline" | "warning";
const ACTION_VARIANT: Record<string, Variant> = {
  power_off: "warning", power_on: "success", destroy: "destructive", apply: "outline",
}; // prettier-ignore

/** last_status is "queued:<task>" (launched; its outcome is in the run history) or "error: <reason>". */
function LastRun({ schedule: s }: { schedule: ScheduleV2 }) {
  const t = useTranslations("ops.schedules");
  const tag = useIntlTag();
  if (!s.last_status) return <span className="text-xs text-muted-foreground">{t("neverRun")}</span>;
  const failed = s.last_status.startsWith("error");
  const when = s.last_run_at ? whenLabel(utcIso(s.last_run_at), Date.now(), tag) : "";
  return (
    <span className="flex flex-col items-start gap-0.5" title={s.last_status}>
      <Badge variant={failed ? "destructive" : "secondary"}>{t(failed ? "status.error" : "status.launched")}</Badge>
      {when ? <span className="text-xs text-muted-foreground">{when}</span> : null}
    </span>
  );
}

function NextRun({ schedule: s }: { schedule: ScheduleV2 }) {
  const t = useTranslations("ops.schedules");
  const tag = useIntlTag();
  if (!s.enabled) return <span className="text-xs text-muted-foreground">{t("paused")}</span>;
  if (!s.next_run_at) return <span className="text-xs text-muted-foreground">—</span>;
  const iso = utcIso(s.next_run_at);
  return <span className="text-sm" title={exactLabel(iso, tag)}>{whenLabel(iso, Date.now(), tag)}</span>;
}

export function ScheduleTable({ data, onToggle, ...more }: {
  data: ScheduleV2[];
  onToggle: (s: ScheduleV2) => void;
  hasMore?: boolean;
  onEndReached?: () => void;
}) {
  const t = useTranslations("ops.schedules");
  const describe = useDescribe();
  const names = new Map((useDeployments(false).data ?? []).map((d) => [String(d.id), d.name]));
  const { ws, api } = useGovernance();
  const policies = useQuery({ queryKey: ["policies", ws], queryFn: () => api.list(), enabled: Boolean(ws) }).data;
  const accounts = useCloudAccounts(ws).data;
  const title = useTranslations("rules.titles");
  const nameOf = (s: ScheduleV2) => {
    if (s.target_kind === "policy") {
      const policy = policies?.find((p) => String(p.id) === s.target_id);
      return policy && (policy.name === policy.template_key ? title(policy.template_key) : policy.name);
    }
    if (!s.target_kind.startsWith("scan_")) return names.get(String(s.target_id));
    const provider = s.target_kind === "scan_account" ? "aws" : s.target_kind.slice("scan_".length);
    return accounts?.find((a) => a.provider === provider && a.bindings.some((b) => String(b.legacy_id) === s.target_id))?.name;
  };
  if (!data.length && !more.hasMore) {
    return <EmptyState icon={<CalendarClock aria-hidden size={28} />} text={t("emptyText")} title={t("emptyTitle")} />;
  }
  return (
    <DataTable<ScheduleV2>
      columns={[
        {
          key: "action", header: t("target"), width: "200px",
          render: (s) => (
            <span className="flex flex-col items-start gap-1">
              <Badge variant={ACTION_VARIANT[s.action] ?? "secondary"}>{t(`actions.${s.action}`)}</Badge>
              <Link className="text-sm font-medium text-primary no-underline hover:underline" href={`/schedules/${s.id}`}>
                {nameOf(s) ?? `${s.target_kind} ${s.target_id ?? ""}`}
              </Link>
            </span>
          ),
        },
        { key: "cron", header: t("schedule"), render: (s) => <span className="text-sm" title={s.cron}>{describe(s)}</span> },
        { key: "next_run_at", header: t("next"), render: (s) => <NextRun schedule={s} /> },
        { key: "last_status", header: t("last"), render: (s) => <LastRun schedule={s} /> },
        {
          key: "enabled", header: t("enabled"), align: "center",
          render: (s) => (
            <span>
              <label className="sr-only" htmlFor={`s-on-${s.id}`}>{t("enabledOf", { id: s.id })}</label>
              <Switch checked={s.enabled} id={`s-on-${s.id}`} onCheckedChange={() => onToggle(s)} />
            </span>
          ),
        },
        { key: "id", header: "", align: "right", width: "300px", render: (s) => <ScheduleActions schedule={s} /> },
      ]}
      data={data}
      getRowKey={(s) => s.id}
      {...more}
      hoverable
    />
  );
}
