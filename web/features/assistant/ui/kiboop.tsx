import Image from "next/image";
import { KIBOOP_PARTS, type Avatar } from "../lib/kiboop-avatars";
import type { Mood } from "../lib/mood";
import styles from "./kiboop.module.css";

type Props = {
  avatar: Avatar;
  size: number;
  mood?: Mood;
  /** Raises the right arm and waves: a hello, or a nudge when something needs a look. */
  waving?: boolean;
  /** Drawn once, no motion: for pickers that show all four at a time. */
  still?: boolean;
};

const at = (units: number) => `${(units / 512) * 100}%`;

/** The Kiboop: body, a right arm that waves and live eyes that look, blink and sleep.
 * Decorative; whatever wraps it carries the name. Still under prefers-reduced-motion. */
export function Kiboop({ avatar, size, mood = "idle", waving = false, still = false }: Props) {
  const { eyes, shoulder, reach } = KIBOOP_PARTS[avatar];
  const part = (name: string) => `/kiboops/${avatar}-${name}.webp`;
  return (
    <span
      aria-hidden="true"
      className={styles.kiboop}
      data-mood={mood}
      data-still={still || undefined}
      data-waving={(waving && !still) || undefined}
      style={{ width: size, height: size, fontSize: Math.round(size * 0.22) }}
    >
      <span className={styles.body}>
        <Image
          alt=""
          className={styles.hand}
          height={256}
          src={part("hand")}
          style={{
            transformOrigin: `${at(shoulder[0])} ${at(shoulder[1])}`,
            ["--reach" as string]: `${reach}deg`,
          }}
          width={256}
        />
        <Image alt="" className={styles.torso} height={256} src={part("body")} width={256} />
        {eyes.map(([x0, x1, y0, y1]) => (
          <span
            className={styles.eye}
            key={x0}
            style={{ left: at(x0), top: at(y0), width: at(x1 - x0), height: at(y1 - y0) }}
          >
            <span className={styles.pupil} />
          </span>
        ))}
      </span>
      <span className={styles.zzz}>
        <span>z</span>
        <span>z</span>
        <span>z</span>
      </span>
    </span>
  );
}
