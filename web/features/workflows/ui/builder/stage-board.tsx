"use client";

import { useState } from "react";
import { Card, Select } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import { kindOf, moveToStage, needsOf, stageOf, stagesOf } from "../../lib/definition";
import { stepDetail, stepLabel } from "../../lib/step-view";
import type { Steps } from "../../types";
import { KIND_ICON } from "./kinds";
import styles from "./workflow-canvas.module.css";

type Props = { steps: Steps; onChange: (s: Steps) => void; onSelect: (key: string) => void };

function StepCard({ stepKey, steps, stages, onChange, onSelect }: Props & { stepKey: string; stages: string[] }) {
  const t = useTranslations("workflows");
  const step = steps[stepKey] ?? {};
  const Icon = KIND_ICON[kindOf(step)];
  const needs = needsOf(steps, stepKey);
  const when = step.when ?? "success";
  return (
    <Card
      className={`${styles.card} flex flex-col gap-1 p-3`}
      draggable
      onDragStart={(e) => e.dataTransfer.setData("text/plain", stepKey)}
    >
      <button className="flex items-center gap-2 border-0 bg-transparent p-0 text-left text-sm font-semibold text-foreground hover:underline" onClick={() => onSelect(stepKey)} type="button">
        <Icon aria-hidden size={14} /> {stepLabel(stepKey, step)}
      </button>
      <span className="font-mono text-xs text-muted-foreground">{stepDetail(step)}</span>
      {needs.length ? (
        <span className={styles.branch}>
          ← {needs.join(", ")}
          {when === "success" ? "" : ` (${t(`edge.${when}`)})`}
        </span>
      ) : null}
      <Select aria-label={`${t("moveTo")} ${stepKey}`} onChange={(e) => onChange(moveToStage(steps, stepKey, e.target.value))} value={stageOf(step)}>
        {stages.map((s) => <option key={s} value={s}>{`${t("moveTo")}: ${s}`}</option>)}
      </Select>
    </Card>
  );
}

/** Kanban of the same workflow: one column per stage, cards = steps, the
 * branch each card hangs from in its footer. Drop a card to change its stage. */
export function StageBoard(props: Props) {
  const t = useTranslations("workflows");
  const { steps, onChange } = props;
  const [over, setOver] = useState<string | null>(null);
  const stages = stagesOf(steps);
  const drop = (stage: string, key: string) => (setOver(null), key && onChange(moveToStage(steps, key, stage)));
  return (
    <div className="flex flex-col gap-2">
      <p className="text-xs text-muted-foreground">{t("boardHint")}</p>
      <div className={styles.board}>
        {stages.map((stage) => {
          const keys = Object.keys(steps).filter((k) => stageOf(steps[k] ?? {}) === stage);
          return (
            <section
              aria-label={stage}
              className={styles.column}
              data-over={over === stage || undefined}
              key={stage}
              onDragLeave={() => setOver(null)}
              onDragOver={(e) => (e.preventDefault(), setOver(stage))}
              onDrop={(e) => drop(stage, e.dataTransfer.getData("text/plain"))}
            >
              <h3 className={styles.columnTitle}>{stage}</h3>
              <ul className={styles.cards}>
                {keys.map((k) => <li key={k}><StepCard {...props} stages={stages} stepKey={k} /></li>)}
                {keys.length === 0 ? <li className="text-xs text-muted-foreground">{t("emptyColumn")}</li> : null}
              </ul>
            </section>
          );
        })}
      </div>
    </div>
  );
}
