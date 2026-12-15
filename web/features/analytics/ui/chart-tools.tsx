"use client";

import { IconButton } from "@sld/ui/icon-button";
import { FileText, Maximize2, Minimize2, Settings2, Sparkles, Trash2 } from "lucide-react";
import { useAskAssistant } from "@/features/assistant/ui/ask-about";
import { tableContext } from "@/features/assistant/lib/page-context";
import { exportCsv } from "@/lib/csv";
import { useTranslations } from "@/lib/i18n-client";
import type { ChartSpec } from "../contracts";
import type { ChartInput } from "../lib/chart-input";
import type { CardKit } from "./chart-card";

/** What the assistant reads about a chart: its definition and the rows it draws. */
export function chartContext(title: string, spec: ChartSpec | undefined, input: ChartInput) {
  const about = { chart: title, spec: spec ?? { type: input.type } };
  return tableContext(about, input.columns, input.rows);
}

const records = (input: ChartInput) =>
  input.rows.map((row) => Object.fromEntries(input.columns.map((name, i) => [name, row[i]])));

const fileName = (title: string) =>
  `${title.replace(/[^\p{L}\p{N}]+/gu, "-").toLowerCase() || "chart"}.csv`;

type Props = {
  kit: CardKit;
  spec?: ChartSpec;
  /** Present for people who may change the dashboard. */
  onSettings?: () => void;
  onRemove?: () => void;
};

/** Header tools: everyone explains, asks, enlarges and exports; editors change and remove. */
export function ChartTools({ kit, spec, onSettings, onRemove }: Props) {
  const t = useTranslations("analytics.tools");
  const ask = useAskAssistant();
  const { title, input, card, full } = kit;
  const rows = input && input.rows.length > 0 ? input : undefined;
  const size = 16;
  return (
    <>
      {rows && (
        <>
          <IconButton
            size="small"
            label={t("explain", { title })}
            icon={<Sparkles size={size} />}
            onClick={() =>
              ask(t("explainPrompt"), chartContext(title, spec, rows), card.current)
            }
          />
        </>
      )}
      <IconButton
        size="small"
        label={full ? t("exitFullscreen") : t("fullscreen")}
        icon={full ? <Minimize2 size={size} /> : <Maximize2 size={size} />}
        onClick={kit.toggleFull}
      />
      {rows && (
        <IconButton
          size="small"
          label={t("csv")}
          icon={<FileText size={size} />}
          onClick={() => exportCsv(fileName(title), records(rows))}
        />
      )}
      {onSettings && (
        <IconButton
          size="small"
          label={t("settings")}
          icon={<Settings2 size={size} />}
          onClick={onSettings}
        />
      )}
      {onRemove && (
        <IconButton
          size="small"
          label={t("remove", { title })}
          icon={<Trash2 size={size} />}
          onClick={onRemove}
        />
      )}
    </>
  );
}
