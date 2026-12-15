import styles from "./engine-badge.module.css";
import { ENGINE_NAMES, EngineMark, knownEngine } from "./engine-marks";

export { ENGINE_NAMES, EngineMark, knownEngine, type EngineName } from "./engine-marks";

/** The IaC engine at a glance: its mark and its name, tinted per engine. */
export function EngineBadge({ engine, size = 14 }: { engine: string; size?: number }) {
  const known = knownEngine(engine);
  return (
    <span className={`${styles.badge} ${styles[known]}`} data-engine={known}>
      <EngineMark engine={known} size={size} />
      <span>{ENGINE_NAMES[known]}</span>
    </span>
  );
}
