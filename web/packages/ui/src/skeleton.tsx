import styles from "./empty-state.module.css";

export type SkeletonProps = { width?: string | number; height?: string | number; label?: string };

/** Loading placeholder. Pass `label` on the outermost one so screen readers hear "loading". */
export function Skeleton({ width = "100%", height = 16, label }: SkeletonProps) {
  return (
    <span
      className={styles.skeleton}
      style={{ width, height }}
      role={label ? "status" : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : true}
    />
  );
}
