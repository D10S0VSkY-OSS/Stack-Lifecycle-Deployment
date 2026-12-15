"use client";

import { Button } from "@sld/ui";
import { ConfirmDialog } from "@sld/ui/confirm-dialog";
import { Skeleton } from "@sld/ui/skeleton";
import dynamic from "next/dynamic";
import { useRef, useState } from "react";
import { useTranslations } from "@/lib/i18n-client";
import { useDashboardsApi } from "./use-dashboards-api";
import type { Dashboard, DashboardChart } from "../contracts";
import type { Box } from "../lib/nudge";
import { ChartCard, ROW_GAP, ROW_HEIGHT, useSeededTitle } from "./chart-card";
import { ChartSettings } from "./chart-settings";
import { ChartTools } from "./chart-tools";
import styles from "./dashboard.module.css";
import { withoutSeededKpis, type BoardItem } from "./use-board";
import { useBoardChange } from "./use-dashboards";

const LayoutEditor = dynamic(() => import("./layout-editor"), {
  ssr: false,
  loading: () => <Skeleton height={320} />,
});

const itemOf = (board: Dashboard, chart: DashboardChart): BoardItem => ({
  id: chart.id,
  title: chart.spec.title,
  box: { i: chart.id, ...chart.layout },
  source: "server",
  dashboardId: board.id,
  editable: board.editable,
  spec: chart.spec,
});

/** The charts at their saved places, each with its header tools. */
function ChartCells({ board }: { board: Dashboard }) {
  const t = useTranslations("analytics.tools");
  const seededTitle = useSeededTitle();
  const common = useTranslations("common");
  const [settings, setSettings] = useState<DashboardChart | null>(null);
  const [removing, setRemoving] = useState<DashboardChart | null>(null);
  const { removeServerChart } = useDashboardsApi();
  const remove = useBoardChange(
    (chart: DashboardChart) => removeServerChart(board.id, chart.id),
    () => setRemoving(null),
  );
  // The overview's KPI row repeats the insights board's single numbers: shown without them.
  const shown = withoutSeededKpis(board);
  const ordered = [...shown.charts].sort(
    (a, b) => a.layout.y - b.layout.y || a.layout.x - b.layout.x,
  );
  const edit = (chart: DashboardChart) => (board.editable ? () => setSettings(chart) : undefined);
  const drop = (chart: DashboardChart) => (board.editable ? () => setRemoving(chart) : undefined);
  return (
    <div className={styles.grid}>
      {ordered.map((chart) => (
        <div
          key={chart.id}
          className={styles.cell}
          style={{
            gridColumn: `${chart.layout.x + 1} / span ${chart.layout.w}`,
            gridRow: `${chart.layout.y + 1} / span ${chart.layout.h}`,
          }}
        >
          <ChartCard
            item={itemOf(board, chart)}
            tools={(kit) => (
              <ChartTools
                kit={kit}
                spec={chart.spec}
                onSettings={edit(chart)}
                onRemove={drop(chart)}
              />
            )}
          />
        </div>
      ))}
      {settings && (
        <ChartSettings
          dashboardId={board.id}
          chart={settings}
          title={seededTitle(settings.spec.title)}
          onClose={() => setSettings(null)}
        />
      )}
      <ConfirmDialog
        open={removing !== null}
        title={t("removeTitle")}
        confirmLabel={t("removeConfirm")}
        cancelLabel={common("cancel")}
        pending={remove.isPending}
        onConfirm={() => removing && remove.mutate(removing)}
        onCancel={() => setRemoving(null)}
      >
        <p>{t("removeText", { title: seededTitle(removing?.spec.title ?? "") })}</p>
      </ConfirmDialog>
    </div>
  );
}

/** Edit mode: drag and resize on the raw saved layout; nothing is stored until Save. */
function Arrange({ board, onDone }: { board: Dashboard; onDone: () => void }) {
  const t = useTranslations("analytics.layout");
  const seededTitle = useSeededTitle();
  const boxes = useRef<Box[] | null>(null);
  const items = board.charts.map((chart) => ({
    id: chart.id,
    title: seededTitle(chart.spec.title),
    box: { i: chart.id, ...chart.layout },
  }));
  const { placeServerCharts } = useDashboardsApi();
  const save = useBoardChange(
    () => placeServerCharts(board.id, boxes.current ?? items.map((item) => item.box)),
    onDone,
  );
  return (
    <div className={styles.arrange}>
      <LayoutEditor
        items={items}
        rowHeight={ROW_HEIGHT}
        gap={ROW_GAP}
        onChange={(next) => (boxes.current = next)}
      />
      {save.error && (
        <p role="alert" className="text-sm text-destructive">
          {save.error.message}
        </p>
      )}
      <div className={styles.toolbar}>
        <Button variant="secondary" onClick={onDone}>
          {t("cancel")}
        </Button>
        <Button disabled={save.isPending} onClick={() => save.mutate(undefined)}>
          {t("save")}
        </Button>
      </div>
    </div>
  );
}

/** Twelve columns; each chart keeps its saved place. Editors arrange them in edit mode. */
export function DashboardGrid({
  board,
  editing,
  onDone,
}: {
  board: Dashboard;
  editing: boolean;
  onDone: () => void;
}) {
  if (editing) return <Arrange board={board} onDone={onDone} />;
  return <ChartCells board={board} />;
}
