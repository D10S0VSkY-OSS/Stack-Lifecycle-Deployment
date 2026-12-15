import type { Look } from "../contracts";
import { DEFAULT_AVATAR } from "../lib/kiboop-avatars";
import type { Mood } from "../lib/mood";
import { Kiboop } from "./kiboop";
import styles from "./companion.module.css";

type Props = { mood?: Mood; look?: Look; size?: number; waving?: boolean };

/** The Kiboop in the person's pick. Decorative; the button around it carries the name. */
export function MascotArt({ mood = "idle", look, size = 72, waving = false }: Props) {
  return (
    <span className={styles.artBox} style={{ width: size, height: size }}>
      <Kiboop avatar={look?.avatar ?? DEFAULT_AVATAR} mood={mood} size={size} waving={waving} />
    </span>
  );
}
