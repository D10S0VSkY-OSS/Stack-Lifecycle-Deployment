"use client";

import { Button } from "@sld/ui";
import { EmptyState } from "@sld/ui/empty-state";
import { Skeleton } from "@sld/ui/skeleton";
import { LayoutGrid, Plus } from "lucide-react";
import { useSearchParams } from "next/navigation";
import { useState } from "react";
import { useTranslations } from "@/lib/i18n-client";
import type { Dashboard } from "../contracts";
import { AddWidget } from "./add-widget";
import { BoardActions } from "./board-actions";
import { DashboardGrid } from "./dashboard-grid";
import { DashboardTabs } from "./dashboard-tabs";
import styles from "./dashboard.module.css";
import { FallbackBoard } from "./fallback-board";
import { RegionHero } from "./region-hero";
import { chosenBoard, useDashboards } from "./use-dashboards";

/** Add widget and edit mode, for people who may change the board. */
function EditTools({
  board,
  editing,
  onEdit,
}: {
  board: Dashboard;
  editing: boolean;
  onEdit: () => void;
}) {
  const t = useTranslations("analytics");
  const [adding, setAdding] = useState(false);
  if (!board.editable) return null;
  return (
    <div className={styles.actions}>
      <Button size="sm" variant="outline" onClick={() => setAdding(true)}>
        <Plus aria-hidden size={15} />
        {t("widget.open")}
      </Button>
      {!editing && (
        <Button size="sm" variant="outline" onClick={onEdit}>
          <LayoutGrid aria-hidden size={15} />
          {t("layout.edit")}
        </Button>
      )}
      {adding && <AddWidget board={board} onClose={() => setAdding(false)} />}
    </div>
  );
}

function Board({ boards, board }: { boards: Dashboard[]; board: Dashboard }) {
  const t = useTranslations("analytics");
  const [editing, setEditing] = useState(false);
  return (
    <>
      <div className={styles.bar}>
        <DashboardTabs boards={boards} current={board.id} />
        <BoardActions board={board} />
        <span className={styles.spacer} />
        <EditTools board={board} editing={editing} onEdit={() => setEditing(true)} />
      </div>
      {board.charts.length || editing ? (
        <DashboardGrid
          key={board.id}
          board={board}
          editing={editing}
          onDone={() => setEditing(false)}
        />
      ) : (
        <EmptyState
          icon={<LayoutGrid size={20} />}
          title={t("noCharts")}
          text={t("noChartsHint")}
        />
      )}
    </>
  );
}

/** The overview's dashboards: tabs, board commands and the chosen board (`?board=`). */
export function DashboardView() {
  const t = useTranslations("analytics");
  const boards = useDashboards();
  const wanted = useSearchParams().get("board");
  if (boards.isPending) return <Skeleton height={320} label={t("loading")} />;
  if (boards.isError)
    return (
      <>
        <RegionHero />
        <FallbackBoard />
      </>
    );
  const board = chosenBoard(boards.data, wanted);
  // A board that already carries a map does not need the hero twice.
  const hasMap = board?.charts.some((chart) => chart.spec.type === "map");
  return (
    <section aria-label={t("board")} className="flex flex-col gap-3">
      {!hasMap && <RegionHero />}
      {board ? (
        <Board key={board.id} boards={boards.data} board={board} />
      ) : (
        <>
          <BoardActions />
          <EmptyState title={t("noBoards")} />
        </>
      )}
    </section>
  );
}
