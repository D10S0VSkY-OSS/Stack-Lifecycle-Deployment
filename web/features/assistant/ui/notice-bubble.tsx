"use client";

import { useQuery } from "@tanstack/react-query";
import { X } from "lucide-react";
import { useTranslations } from "@/lib/i18n-client";
import { useState } from "react";
import { useAssistantApi } from "../api";
import type { Notice } from "../contracts";
import type { Position } from "../lib/drag-position";
import styles from "./bubble.module.css";
import { useAssistantDock } from "./dock-context";
import { noticeKeys } from "./notice-list";

/** Room the launcher takes, so the bubble sits just to its left. */
const LAUNCHER_WIDTH = 80;

/** Unread notices newer than the last time the person looked; opening the panel or closing
 * the bubble counts as looking. */
function useFreshNotices(unread: number, open: boolean) {
  const [seen, setSeen] = useState(0);
  if (open && seen !== unread) setSeen(unread);
  if (unread < seen) setSeen(unread); // some were read elsewhere
  return { fresh: !open && unread > seen, dismiss: () => setSeen(unread) };
}

function Latest({ notice }: { notice: Notice }) {
  return <strong className={styles.title}>{notice.title}</strong>;
}

/** the assistant's speech bubble when new notices arrive: a click opens them in the chat panel. */
export function NoticeBubble(props: { unread: number; at: Position }) {
  const { unread, at } = props;
  const t = useTranslations("assistant.bubble");
  const dock = useAssistantDock();
  const { fresh, dismiss } = useFreshNotices(unread, dock.open);
  const { listNotices, ready } = useAssistantApi();
  const latest = useQuery({
    queryKey: [...noticeKeys.unread, "latest", unread],
    queryFn: async () => {
      const page = await listNotices().catch(() => null);
      return page?.items.find((n) => n.state === "unread") ?? null;
    },
    enabled: fresh && ready,
  });
  if (!fresh) return null;
  const style = { right: at.right + LAUNCHER_WIDTH, bottom: at.bottom + 24 };
  return (
    <div className={styles.bubble} style={style} role="status">
      <button type="button" className={styles.open} onClick={dock.showNotices}>
        <span>{t("new", { count: unread })}</span>
        {latest.data && <Latest notice={latest.data} />}
        <span className={styles.cta}>{t("open")}</span>
      </button>
      <button type="button" className={styles.close} aria-label={t("close")} onClick={dismiss}>
        <X size={14} aria-hidden="true" />
      </button>
    </div>
  );
}
