"use client";

import { Button, Label, Textarea } from "@sld/ui";
import { Dialog } from "@sld/ui/dialog";
import { SegmentedControl } from "@sld/ui/segmented";
import { useId, useState } from "react";
import { tableContext } from "@/features/assistant/lib/page-context";
import { useAskAssistant } from "@/features/assistant/ui/ask-about";
import { useTranslations } from "@/lib/i18n-client";
import { useDashboardsApi } from "./use-dashboards-api";
import type { ChartSpec, Dashboard } from "../contracts";
import { CATALOGUE, catalogueSpec } from "../lib/catalogue";
import styles from "./dashboard.module.css";
import { SpecFields } from "./spec-fields";
import { useBoardChange } from "./use-dashboards";

type Mode = "catalogue" | "prompt" | "custom";
const BLANK: ChartSpec = {
  type: "bar",
  title: "",
  query: { metric: "deployments", dimension: "status", period: "last_30_days" },
  options: {},
};

/** The assistant proposes the chart in the chat; its button adds it to this board (`?board=`). */
function PromptForm({ board, onSent }: { board: Dashboard; onSent: () => void }) {
  const t = useTranslations("analytics.widget");
  const ask = useAskAssistant();
  const id = useId();
  const send = (form: FormData) => {
    const text = String(form.get("prompt") ?? "").trim();
    if (!text) return;
    onSent();
    // Fixed instruction; the board name only travels as data inside the context block.
    const about = {
      request: "Propose this as a new chart with ui_propose_chart; they add it with its button.",
      dashboard: board.name,
    };
    ask(text, tableContext(about, [], []));
  };
  return (
    <form action={send} className="flex flex-col gap-3">
      <Label htmlFor={id}>{t("promptLabel")}</Label>
      <Textarea
        id={id}
        name="prompt"
        rows={3}
        maxLength={1000}
        placeholder={t("promptPlaceholder")}
      />
      <div className="flex justify-end">
        <Button type="submit">{t("promptSend")}</Button>
      </div>
    </form>
  );
}

/** Adds a widget to the board: from the catalogue, by asking the assistant, or built by hand. */
export function AddWidget({ board, onClose }: { board: Dashboard; onClose: () => void }) {
  const t = useTranslations("analytics.widget");
  const ts = useTranslations("analytics.spec");
  const common = useTranslations("common");
  const [mode, setMode] = useState<Mode>("catalogue");
  const [draft, setDraft] = useState(BLANK);
  const { addChart } = useDashboardsApi();
  const add = useBoardChange((spec: ChartSpec) => addChart(board.id, spec), onClose);
  const modes = (["catalogue", "prompt", "custom"] as const).map((id) => ({
    id,
    label: t(`modes.${id}`),
  }));
  return (
    <Dialog open size="wide" title={t("title")} closeLabel={common("close")} onClose={onClose}>
      <div className="flex flex-col gap-4">
        <SegmentedControl
          label={t("how")}
          options={modes}
          value={mode}
          onChange={(id) => setMode(id as Mode)}
        />
        {mode === "catalogue" && (
          <ul className={styles.catalogue}>
            {Object.keys(CATALOGUE).map((key) => (
              <li key={key}>
                <button
                  type="button"
                  className={styles.preset}
                  disabled={add.isPending}
                  onClick={() => add.mutate(catalogueSpec(key, t(`catalogue.${key}`)))}
                >
                  <span className={styles.presetTitle}>{t(`catalogue.${key}`)}</span>
                  <span className={styles.presetType}>{ts(`types.${CATALOGUE[key]!.type}`)}</span>
                </button>
              </li>
            ))}
          </ul>
        )}
        {mode === "prompt" && <PromptForm board={board} onSent={onClose} />}
        {mode === "custom" && (
          <form action={() => add.mutate(draft)} className="flex flex-col gap-3">
            <SpecFields draft={draft} onChange={setDraft} />
            <div className="flex justify-end">
              <Button type="submit" disabled={add.isPending || !draft.title.trim()}>
                {t("add")}
              </Button>
            </div>
          </form>
        )}
        {add.error && (
          <p role="alert" className="text-sm text-destructive">
            {add.error.message}
          </p>
        )}
      </div>
    </Dialog>
  );
}
