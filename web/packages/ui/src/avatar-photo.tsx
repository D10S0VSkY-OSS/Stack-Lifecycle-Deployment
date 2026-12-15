"use client";

import { useState } from "react";
import styles from "./controls.module.css";

// Photos that failed once in this page: not asked again, so no 404 storm per render.
const failed = new Set<string>();

/** The person's photo over their initials; on any error it steps aside for them. */
export function AvatarPhoto({ src }: { src: string }) {
  const [broken, setBroken] = useState(() => failed.has(src));
  if (broken) return null;
  // The wrapping avatar already carries the name (or is decorative): the image adds none.
  return (
    <img
      alt=""
      className={styles.photo}
      decoding="async"
      loading="lazy"
      onError={() => {
        failed.add(src);
        setBroken(true);
      }}
      src={src}
    />
  );
}
