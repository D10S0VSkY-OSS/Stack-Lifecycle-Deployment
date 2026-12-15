"use client";

import { Button } from "@sld/ui";
import { Dialog } from "@sld/ui/dialog";
import { useState } from "react";
import { useTranslations } from "@/lib/i18n-client";
import { useDashboardsApi } from "./use-dashboards-api";
import type { DashboardChart } from "../contracts";
import { SpecFields } from "./spec-fields";
import { useBoardChange } from "./use-dashboards";

type Props = { dashboardId: string; chart: DashboardChart; title: string; onClose: () => void };

/** Title, type and query of one chart; saved for everyone who sees the dashboard. */
export function ChartSettings({ dashboardId, chart, title, onClose }: Props) {
  const t = useTranslations("analytics.spec");
  const common = useTranslations("common");
  const [draft, setDraft] = useState(chart.spec);
  const { updateChart } = useDashboardsApi();
  const save = useBoardChange(() => updateChart(dashboardId, chart.id, draft), onClose);
  return (
    <Dialog
      open
      size="wide"
      title={t("heading", { title })}
      closeLabel={common("close")}
      onClose={onClose}
    >
      <form action={() => save.mutate(undefined)} className="flex flex-col gap-4">
        <SpecFields draft={draft} onChange={setDraft} placeholder={title} />
        {save.error && (
          <p role="alert" className="text-sm text-destructive">
            {save.error.message}
          </p>
        )}
        <div className="flex justify-end gap-2">
          <Button type="button" variant="ghost" onClick={onClose}>
            {common("cancel")}
          </Button>
          <Button type="submit" disabled={save.isPending}>
            {common("save")}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
