"use client";

import { Badge, Button } from "@sld/ui";
import { EmptyState } from "@sld/ui/empty-state";
import { Skeleton } from "@sld/ui/skeleton";
import { useInfiniteQuery, useQueryClient } from "@tanstack/react-query";
import { Inbox } from "lucide-react";
import Link from "next/link";
import { useTransition } from "react";
import { useTranslations } from "@/lib/i18n-client";
import { useAssistantApi } from "../api";
import type { Notice, NoticeState } from "../contracts";
import { evidenceHref } from "../lib/notice-text";
import { useAssistantDock } from "./dock-context";
import { NoticeDrivers } from "./notice-drivers";
import styles from "./notices.module.css";

const TONE = { info: "secondary", warning: "outline", high: "destructive" } as const;

export const noticeKeys = {
  list: ["assistant-notices"] as const,
  unread: ["assistant-notices-unread"] as const,
};

/** The person's inbox: failed deployments, drift, policies, schedules and cost spikes. */
export function NoticeList() {
  const t = useTranslations("assistant.notices");
  const { listNotices, ready } = useAssistantApi();
  const inbox = useInfiniteQuery({
    queryKey: noticeKeys.list,
    initialPageParam: undefined as string | undefined,
    queryFn: ({ pageParam }) => listNotices(pageParam),
    getNextPageParam: (page) => page.next_cursor ?? undefined,
    retry: false,
    enabled: ready,
  });
  if (inbox.isPending) return <Skeleton height={120} />;
  const notices = inbox.data?.pages.flatMap((page) => page.items) ?? [];
  if (inbox.isError || notices.length === 0)
    return (
      <EmptyState
        icon={<Inbox size={18} />}
        title={inbox.isError ? t("failed") : t("empty")}
        text={t("emptyHint")}
      />
    );
  return (
    <div className={styles.list}>
      <ul className={styles.items}>
        {notices.map((notice) => (
          <NoticeItem key={notice.id} notice={notice} />
        ))}
      </ul>
      {inbox.hasNextPage && (
        <Button
          variant="ghost"
          size="small"
          disabled={inbox.isFetchingNextPage}
          onClick={() => inbox.fetchNextPage()}
        >
          {t("more")}
        </Button>
      )}
    </div>
  );
}

/** Read or dismissed; both lists refresh afterwards. */
function useMark(notice: Notice) {
  const queries = useQueryClient();
  const { setNoticeState } = useAssistantApi();
  const [pending, startTransition] = useTransition();
  const mark = (state: NoticeState) =>
    startTransition(async () => {
      await setNoticeState(notice.id, state).catch(() => null);
      await queries.invalidateQueries({ queryKey: noticeKeys.list });
      await queries.invalidateQueries({ queryKey: noticeKeys.unread });
    });
  return { mark, pending };
}

function NoticeItem({ notice }: { notice: Notice }) {
  const t = useTranslations("assistant.notices");
  const dock = useAssistantDock();
  const { mark, pending } = useMark(notice);
  const unread = notice.state === "unread";
  const ask = () => {
    if (unread) mark("read");
    dock.ask(t("askPrompt", { title: notice.title, body: notice.body }));
  };
  return (
    <li className={unread ? `${styles.item} ${styles.unread}` : styles.item}>
      <div className={styles.head}>
        <Badge variant={TONE[notice.severity]}>{t(`severity.${notice.severity}`)}</Badge>
        {notice.status === "resolved" && <Badge>{t("resolved")}</Badge>}
        {unread && <span className={styles.srOnly}>{t("unread")}</span>}
      </div>
      <p className={styles.title}>{notice.title}</p>
      <p className={styles.body}>{notice.body}</p>
      <NoticeDrivers notice={notice} />
      <div className={styles.actions}>
        <EvidenceLinks notice={notice} />
        <Button variant="pastel" size="small" onClick={ask}>
          {t("ask")}
        </Button>
        {unread && (
          <Button variant="ghost" size="small" disabled={pending} onClick={() => mark("read")}>
            {t("markRead")}
          </Button>
        )}
        <Button variant="ghost" size="small" disabled={pending} onClick={() => mark("dismissed")}>
          {t("dismiss")}
        </Button>
      </div>
    </li>
  );
}

function EvidenceLinks({ notice }: { notice: Notice }) {
  const t = useTranslations("assistant.notices");
  return notice.evidence.map((item) => {
    const href = evidenceHref(item.href);
    return href ? (
      <Link key={item.href} href={href} className={styles.link}>
        {item.label || t("evidence")}
      </Link>
    ) : null;
  });
}
