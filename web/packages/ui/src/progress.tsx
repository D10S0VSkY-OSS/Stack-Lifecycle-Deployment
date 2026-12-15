import styles from "./controls.module.css";

export type StatusTone = "slate" | "cyan" | "ink" | "green" | "orange" | "red";

/** A thin bar with its percentage; the value is clamped to 0–100. */
export function Progress({
  value,
  tone = "ink",
  label,
  showValue = true,
}: {
  value: number;
  tone?: StatusTone;
  label: string;
  showValue?: boolean;
}) {
  const pct = Math.round(Math.min(100, Math.max(0, value)));
  return (
    <span className={styles.progress}>
      <span
        aria-label={label}
        aria-valuemax={100}
        aria-valuemin={0}
        aria-valuenow={pct}
        className={styles.track}
        role="progressbar"
      >
        <span className={styles.fill} data-tone={tone} style={{ width: `${pct}%` }} />
      </span>
      {showValue ? (
        <span aria-hidden className={styles.pct}>
          {pct} %
        </span>
      ) : null}
    </span>
  );
}

/** A coloured dot that names a status in a column header or a legend. */
export function StatusDot({ tone }: { tone: StatusTone }) {
  return <span aria-hidden className={styles.dot} data-tone={tone} />;
}
