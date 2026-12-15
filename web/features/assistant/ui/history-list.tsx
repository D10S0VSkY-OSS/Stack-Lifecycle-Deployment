"use client";

import { Badge, Button } from "@sld/ui";
import { EmptyState } from "@sld/ui/empty-state";
import { IconButton } from "@sld/ui/icon-button";
import { Skeleton } from "@sld/ui/skeleton";
import { History, Trash2 } from "lucide-react";
import { useTranslations } from "@/lib/i18n-client";
import type { ConversationSummary } from "../contracts";
import {
  useConversationList,
  useDeleteConversation,
  useReopenConversation,
} from "../lib/use-conversations";
import { useAssistantDock } from "./dock-context";
import styles from "./notices.module.css";

const WHEN = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });

/** The person's last conversations with the assistant, to reopen or delete. */
export function HistoryList() {
  const t = useTranslations("assistant.history");
  const list = useConversationList();
  if (list.isPending) return <Skeleton height={120} />;
  if (list.isError || list.data.length === 0)
    return (
      <EmptyState
        icon={<History size={18} />}
        title={list.isError ? t("failed") : t("empty")}
        text={t("emptyHint")}
      />
    );
  return (
    <div className={styles.list}>
      <ul className={styles.items}>
        {list.data.map((conversation) => (
          <HistoryItem key={conversation.id} item={conversation} />
        ))}
      </ul>
    </div>
  );
}

function HistoryItem({ item }: { item: ConversationSummary }) {
  const t = useTranslations("assistant.history");
  const dock = useAssistantDock();
  const reopen = useReopenConversation();
  const remove = useDeleteConversation();
  const current = item.id === dock.session.id;
  const busy = reopen.isPending || remove.isPending;
  return (
    <li className={current ? `${styles.item} ${styles.unread}` : styles.item}>
      <div className={styles.head}>
        {current && <Badge>{t("current")}</Badge>}
        <time className={styles.body} dateTime={item.updated_at}>
          {WHEN.format(new Date(item.updated_at))}
        </time>
      </div>
      <p className={styles.title}>{item.title}</p>
      <div className={styles.actions}>
        <Button
          variant="pastel"
          size="small"
          disabled={busy || dock.running}
          onClick={() => reopen.mutate(item.id)}
        >
          {t("open")}
        </Button>
        <IconButton
          label={t("delete", { title: item.title })}
          icon={<Trash2 size={16} />}
          size="small"
          disabled={busy}
          onClick={() => remove.mutate(item.id)}
        />
      </div>
    </li>
  );
}
