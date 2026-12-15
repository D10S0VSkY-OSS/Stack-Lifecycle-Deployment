"use client";

import { Button } from "@sld/ui";
import { Skeleton } from "@sld/ui/skeleton";
import { useQueryClient } from "@tanstack/react-query";
import dynamic from "next/dynamic";
import { LayoutGrid } from "lucide-react";
import { useRef, useState } from "react";
import { useTranslations } from "@/lib/i18n-client";
import type { DashboardsApi } from "../api";
import { useDashboardsApi } from "./use-dashboards-api";
import { saveLayout } from "../lib/local-board";
import type { Box } from "../lib/nudge";
import { ChartCard, ROW_GAP, ROW_HEIGHT, useSeededTitle } from "./chart-card";
import styles from "./dashboard.module.css";
import { boardKeys, useBoard, useRemoveChart, type BoardItem } from "./use-board";

const LayoutEditor = dynamic(() => import("./layout-editor"), {
  ssr: false,
  loading: () => <Skeleton height={320} />,
});

type Board = ReturnType<typeof useBoard>;

function ChartCells({ board }: { board: Board }) {
  const remove = useRemoveChart();
  const ordered = [...board.items].sort((a, b) => a.box.y - b.box.y || a.box.x - b.box.x);
  const removable = (item: BoardItem) =>
    item.source === "local" || (item.source === "server" && item.editable === true);
  return (
    <div className={styles.grid}>
      {ordered.map((item) => (
        <div
          key={item.id}
          className={styles.cell}
          style={{
            gridColumn: `${item.box.x + 1} / span ${item.box.w}`,
            gridRow: `${item.box.y + 1} / span ${item.box.h}`,
          }}
        >
          <ChartCard
            item={item}
            onRemove={removable(item) ? () => remove.mutate(item) : undefined}
          />
        </div>
      ))}
    </div>
  );
}

/** Saves the new places of the charts of each dashboard the person may change. */
function placeOnServer(api: DashboardsApi, items: BoardItem[], boxes: Box[]) {
  const owner = new Map(items.filter((i) => i.editable).map((i) => [i.id, i.dashboardId]));
  const byBoard = new Map<string, Box[]>();
  for (const box of boxes) {
    const id = owner.get(box.i);
    if (id) byBoard.set(id, [...(byBoard.get(id) ?? []), box]);
  }
  byBoard.forEach((list, id) => void api.placeServerCharts(id, list).catch(() => null));
}

/** Arranging mode: the editor plus Save and Cancel; nothing is stored until Save. */
function Arrange({ board, onDone }: { board: Board; onDone: () => void }) {
  const t = useTranslations("analytics.layout");
  const seededTitle = useSeededTitle();
  const client = useQueryClient();
  const api = useDashboardsApi();
  const boxes = useRef<Box[] | null>(null);
  const items = board.items.map((item) => ({ id: item.id, title: seededTitle(item.title), box: item.box }));
  const save = () => {
    const next = boxes.current ?? items.map((item) => item.box);
    saveLayout(next);
    placeOnServer(api, board.items, next);
    void client.invalidateQueries({ queryKey: boardKeys.layout });
    onDone();
  };
  return (
    <div className={styles.arrange}>
      <LayoutEditor
        items={items}
        rowHeight={ROW_HEIGHT}
        gap={ROW_GAP}
        onChange={(next) => (boxes.current = next)}
      />
      <div className={styles.toolbar}>
        <Button variant="secondary" onClick={onDone}>
          {t("cancel")}
        </Button>
        <Button onClick={save}>{t("save")}</Button>
      </div>
    </div>
  );
}

/** Without a dashboards API: insights from our own data plus charts kept in this browser. */
export function FallbackBoard() {
  const t = useTranslations("analytics.layout");
  const ta = useTranslations("analytics");
  const board = useBoard();
  const [arranging, setArranging] = useState(false);
  if (board.loading) return <Skeleton height={320} label="loading" />;
  if (arranging) return <Arrange board={board} onDone={() => setArranging(false)} />;
  return (
    <section aria-labelledby="board-title" className="flex flex-col gap-3">
      <div className={styles.section}>
        <h2 className={styles.sectionTitle} id="board-title">
          {ta("board")}
        </h2>
        <Button size="sm" variant="ghost" onClick={() => setArranging(true)}>
          <LayoutGrid aria-hidden size={15} strokeWidth={1.75} />
          {t("edit")}
        </Button>
      </div>
      <ChartCells board={board} />
    </section>
  );
}
