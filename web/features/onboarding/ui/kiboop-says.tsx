import type { ReactNode } from "react";
import { Kiboop } from "@/features/assistant/ui/kiboop";
import { DEFAULT_AVATAR, type Avatar } from "@/features/assistant/lib/kiboop-avatars";
import styles from "./kiboop-says.module.css";

/** The Kiboop guiding the first steps: it waves and says what comes next. */
export function KiboopSays({ title, text, avatar = DEFAULT_AVATAR, children }: {
  title: string;
  text: string;
  avatar?: Avatar;
  children?: ReactNode;
}) {
  return (
    <div className={styles.root}>
      <Kiboop avatar={avatar} size={112} waving />
      <div className={styles.bubble}>
        <h1 className={styles.title}>{title}</h1>
        <p className={styles.text}>{text}</p>
        {children}
      </div>
    </div>
  );
}
