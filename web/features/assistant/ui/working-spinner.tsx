import { BrandSpinner } from "@sld/ui/brand";
import styles from "./working-spinner.module.css";

/** The SLD logo stacking its layers while the agent replies; the label carries the meaning. */
export function WorkingSpinner({ label }: { label: string }) {
  return (
    <span className={styles.wrap} role="status">
      <span className={styles.mark}>
        <BrandSpinner size={20} label="" />
      </span>
      <span className={styles.label}>{label}</span>
    </span>
  );
}
