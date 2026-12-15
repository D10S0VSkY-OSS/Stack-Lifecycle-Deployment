import { ArrowDownRight, ArrowUpRight } from "lucide-react";
import type { ReactNode } from "react";
import { Sparkline } from "./sparkline";
import styles from "./stat-card.module.css";

export type StatDelta = {
  /** Already formatted, e.g. "+8,4 %". */
  text: string;
  direction: "up" | "down";
  /** Whether the change is good news (green) or needs a look (orange). */
  tone?: "positive" | "negative" | "neutral";
  /** Spoken version of the delta. */
  label?: string;
};

type StatCardProps = {
  label: ReactNode;
  value: ReactNode;
  unit?: ReactNode;
  delta?: StatDelta;
  trend?: number[];
  footnote?: ReactNode;
};

/** A headline number: label, mono value with unit, delta and a sparkline. */
export function StatCard({ label, value, unit, delta, trend, footnote }: StatCardProps) {
  const Arrow = delta?.direction === "down" ? ArrowDownRight : ArrowUpRight;
  return (
    <section className={`sld-card ${styles.card}`}>
      <h2 className={styles.label}>{label}</h2>
      <p className={styles.value}>
        {value}
        {unit ? <span className={styles.unit}>{unit}</span> : null}
      </p>
      <div className={styles.foot}>
        {delta ? (
          <span
            aria-label={delta.label}
            className={styles.delta}
            data-tone={delta.tone ?? "neutral"}
          >
            <Arrow aria-hidden size={14} />
            {delta.text}
          </span>
        ) : (
          <span className={styles.note}>{footnote}</span>
        )}
        {trend ? (
          <span className={styles.spark}>
            <Sparkline values={trend} />
          </span>
        ) : null}
      </div>
    </section>
  );
}
