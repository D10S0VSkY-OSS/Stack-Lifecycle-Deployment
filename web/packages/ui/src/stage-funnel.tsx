import type { StatusTone } from "./progress";
import styles from "./stage-funnel.module.css";

export type FunnelStage = {
  id: string;
  label: string;
  value: number;
  tone: StatusTone;
  caption?: string;
};

/** Stages side by side; each block's height follows its share of the largest one. */
export function StageFunnel({ stages, label }: { stages: FunnelStage[]; label: string }) {
  const max = Math.max(1, ...stages.map((s) => s.value));
  return (
    <figure aria-label={label} className={styles.funnel}>
      <ol className={styles.bars}>
        {stages.map((stage) => (
          <li key={stage.id} className={styles.stage}>
            <span
              className={styles.block}
              data-tone={stage.tone}
              style={{ height: `${30 + (stage.value / max) * 70}%` }}
            >
              {stage.value}
            </span>
            <span className={styles.caption}>
              <span className={styles.name} title={stage.label}>
                {stage.label}
              </span>
              {stage.caption ? <span>{stage.caption}</span> : null}
            </span>
          </li>
        ))}
      </ol>
    </figure>
  );
}
