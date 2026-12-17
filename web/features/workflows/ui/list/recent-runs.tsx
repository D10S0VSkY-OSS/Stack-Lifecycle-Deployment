"use client";

import Link from "next/link";
import { ChevronRight, History } from "lucide-react";
import { Badge } from "@sld/ui";
import { Avatar } from "@sld/ui/avatar";
import { useMemberAvatar } from "@/features/members/lib/avatar";
import { useReveal } from "@sld/ui/use-reveal";
import { EmptyState } from "@sld/ui/empty-state";
import { useTranslations } from "@/lib/i18n-client";
import { recentRuns, type ListedRun } from "../../lib/list-view";
import { FINISHED, RUN_VARIANT } from "../../types";
import list from "./list.module.css";
import styles from "./runs.module.css";
import { RunDate } from "./run-date";

const minutesSince = (at: string | null | undefined) =>
  Math.max(0, Math.round((Date.now() - (Date.parse(at ?? "") || Date.now())) / 60_000));

/** When it started; while active, how long it has been going (the API has no end time). */
function RunWhen({ run }: { run: ListedRun }) {
  const t = useTranslations("workflowList");
  const active = !FINISHED.includes(run.status) && run.created_at;
  return active ? (
    <span>{t("runningFor", { minutes: minutesSince(run.created_at) })}</span>
  ) : (
    <RunDate at={run.created_at} />
  );
}

function RunRow({ run, workflowName }: { run: ListedRun; workflowName: string }) {
  const t = useTranslations("workflowList");
  const avatarOf = useMemberAvatar();
  return (
    <li className={styles.row}>
      <Badge variant={RUN_VARIANT[run.status] ?? "secondary"}>{t(`statuses.${run.status}`)}</Badge>
      <span className={styles.main}>
        <Link className={styles.title} href={`/workflows/runs/${String(run.id)}`}>
          {t("runOf", { id: run.id, name: workflowName })}
        </Link>
        <span className={styles.sub}>
          {run.action ? <Badge variant="outline">{run.action}</Badge> : null}
          {run.username ? (
            <span className={styles.who}>
              <Avatar name={run.username} size={18} src={avatarOf(run.username)} />
              {t("by", { name: run.username })}
            </span>
          ) : null}
          <RunWhen run={run} />
        </span>
      </span>
      <ChevronRight aria-hidden className={styles.chevron} size={16} />
    </li>
  );
}

/** The runs of every workflow, newest first, each linking to its detail; more as you scroll. */
export function RecentRuns({
  runs,
  workflowNames,
  hasMore,
  loadMore,
}: {
  runs: ListedRun[];
  hasMore: boolean;
  loadMore: () => void;
  workflowNames: Map<number, string>;
}) {
  const t = useTranslations("workflowList");
  const { limit, sentinel, pending } = useReveal(runs.length, { hasMore, onEndReached: loadMore });
  return (
    <section aria-labelledby="wf-runs" className={list.section}>
      <h2 className={list.sectionTitle} id="wf-runs">
        {t("runsTitle")}
      </h2>
      {runs.length === 0 ? (
        <EmptyState
          icon={<History size={28} />}
          text={t("runsEmptyText")}
          title={t("runsEmptyTitle")}
        />
      ) : (
        <ul className={styles.list}>
          {recentRuns(runs, limit).map((run) => (
            <RunRow
              key={run.id}
              run={run}
              workflowName={workflowNames.get(run.workflow_id) ?? t("unknownWorkflow")}
            />
          ))}
        </ul>
      )}
      {pending ? <div aria-hidden className="h-px" ref={sentinel} /> : null}
    </section>
  );
}
