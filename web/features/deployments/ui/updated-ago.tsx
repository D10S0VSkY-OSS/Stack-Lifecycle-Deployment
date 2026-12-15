"use client";

import { useEffect, useState } from "react";
import { useTranslations } from "@/lib/i18n-client";
import styles from "./board.module.css";

const TICK_MS = 15_000;

/** "Updated 2 min ago", refreshed every few seconds. */
export function UpdatedAgo({ at }: { at: number }) {
  const t = useTranslations("time");
  const td = useTranslations("deployments");
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), TICK_MS);
    return () => clearInterval(id);
  }, []);
  if (!at) return null;
  const seconds = Math.max(0, Math.round((now - at) / 1000));
  const when =
    seconds < 10
      ? t("now")
      : seconds < 60
        ? t("seconds", { count: seconds })
        : seconds < 3600
          ? t("minutes", { count: Math.floor(seconds / 60) })
          : t("hours", { count: Math.floor(seconds / 3600) });
  return <span className={styles.updated}>{td("updated", { when })}</span>;
}
