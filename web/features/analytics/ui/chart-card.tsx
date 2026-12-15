"use client";

import { Card } from "@sld/ui";
import { IconButton } from "@sld/ui/icon-button";
import { Skeleton } from "@sld/ui/skeleton";
import { useQuery } from "@tanstack/react-query";
import { X } from "lucide-react";
import { useRef, type ReactNode, type RefObject } from "react";
import { translate } from "@/lib/i18n";
import { useLocale, useMessageValues, useTranslations } from "@/lib/i18n-client";
import { useDashboardsApi } from "./use-dashboards-api";
import type { ChartInput } from "../lib/chart-input";
import { tableInput } from "../lib/table-input";
import { ChartBody } from "./chart-body";
import styles from "./dashboard.module.css";
import type { BoardItem } from "./use-board";
import { useFullscreen } from "./use-fullscreen";

export const ROW_HEIGHT = 72;
export const ROW_GAP = 16; // --space-4, the grid gap (also the editor's margin)
const CHROME = 72; // card padding, title and the gap under it

/** What the header tools work with: the rows on screen and the card to enlarge. */
export type CardKit = {
  title: string;
  input?: ChartInput;
  card: RefObject<HTMLDivElement | null>;
  full: boolean;
  toggleFull: () => void;
};

/** The server seeds the default insights in English; show those titles in Spanish
 * (and in the workspace's word for a project). */
export function useSeededTitle() {
  const values = useMessageValues();
  const locale = useLocale();
  return (title: string) => {
    const key = `analytics.seeded.${title}`;
    const text = translate(key, values, locale);
    return text === key ? title : text;
  };
}

/** Rows of a block: the ones it carries, or its saved query run again by the API. */
function useItemInput(item: BoardItem, title: string) {
  const t = useTranslations("assistant.tools");
  const { spec } = item;
  const { chartData } = useDashboardsApi();
  const rows = useQuery({
    queryKey: ["dashboard", "data", spec],
    queryFn: () => chartData(spec!),
    retry: false,
    enabled: !item.input && !!spec && spec.type !== "map",
  });
  if (item.input) return { input: item.input, pending: false, failed: false };
  if (spec?.type === "map")
    return { input: tableInput(spec, NO_ROWS, title, ""), pending: false, failed: false };
  const input = rows.data && spec && tableInput(spec, rows.data, title, t("otherSeries"));
  return { input: input || undefined, pending: rows.isPending, failed: rows.isError };
}

/** The map draws from /deployment-regions, not from chart rows. */
const NO_ROWS = { columns: [], rows: [], category_column: "", value_columns: [] };

type Props = { item: BoardItem; tools?: (kit: CardKit) => ReactNode; onRemove?: () => void };

/** One block of the board, sized by its place on the grid; tools sit in its header. */
export function ChartCard({ item, tools, onRemove }: Props) {
  const t = useTranslations("analytics");
  const missing = useTranslations("assistant.tools");
  const seededTitle = useSeededTitle();
  const card = useRef<HTMLDivElement>(null);
  const { full, toggle } = useFullscreen(card);
  const title = seededTitle(item.title);
  const { input, pending, failed } = useItemInput(item, title);
  const fitted = Math.max(160, item.box.h * (ROW_HEIGHT + ROW_GAP) - ROW_GAP - CHROME);
  const height = full ? Math.max(fitted, window.innerHeight - 160) : fitted;
  return (
    <div ref={card} className={styles.frame}>
      <Card className={styles.card} role="group" aria-label={title}>
        <header className={styles.cardHead}>
          <h2 className={styles.cardTitle}>{title}</h2>
          <div className={styles.tools}>
            {tools?.({ title, input, card, full, toggleFull: toggle })}
            {onRemove && (
              <IconButton
                label={t("remove", { title })}
                icon={<X size={16} />}
                size="small"
                onClick={onRemove}
              />
            )}
          </div>
        </header>
        <div className={styles.cardBody}>
          {pending && <Skeleton height={height} />}
          {failed && <p className={styles.help}>{missing("chartMissing")}</p>}
          {input && (
            <ChartBody input={input} label={title} height={height} emptyHint={t("emptyHint")} />
          )}
        </div>
      </Card>
    </div>
  );
}
