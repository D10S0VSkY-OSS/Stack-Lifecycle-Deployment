"use client";

import Link from "next/link";
import { Clock } from "lucide-react";
import { Badge } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import { nodeCount, type ListedRun } from "../../lib/list-view";
import { RUN_VARIANT, type WorkflowDef } from "../../types";
import { FlowCover } from "./flow-cover";
import styles from "./list.module.css";
import { RunDate } from "./run-date";
import { WorkflowMenu } from "./workflow-menu";

function LastRun({ run }: { run: ListedRun | undefined }) {
  const t = useTranslations("workflowList");
  if (!run) return <span>{t("neverRun")}</span>;
  return (
    <span className="inline-flex items-center gap-1.5" title={t("lastRun")}>
      <Badge variant={RUN_VARIANT[run.status] ?? "secondary"}>{t(`statuses.${run.status}`)}</Badge>
      <Clock aria-hidden size={13} />
      <RunDate at={run.created_at} />
    </span>
  );
}

/** One workflow: name (opens the editor), project, node count, last run and its actions. */
export function WorkflowCard({
  workflow,
  lastRun,
  projectName,
}: {
  workflow: WorkflowDef;
  lastRun: ListedRun | undefined;
  projectName: string;
}) {
  const t = useTranslations("workflowList");
  return (
    <li>
      <article className={styles.card}>
        <FlowCover steps={workflow.definition.environments ?? {}} />
        <div className={styles.body}>
          <header className={styles.cardHead}>
            <span className={styles.titles}>
              <Link
                className={`${styles.name} ${styles.link}`}
                href={`/workflows/${String(workflow.id)}`}
              >
                {workflow.name}
              </Link>
              <span className={styles.muted}>
                {t("project")}: {projectName}
              </span>
            </span>
            <WorkflowMenu workflow={workflow} />
          </header>
          {workflow.description ? <p className={styles.muted}>{workflow.description}</p> : null}
          <footer className={styles.meta}>
            <Badge variant="outline">{t("nodes", { count: nodeCount(workflow) })}</Badge>
            <LastRun run={lastRun} />
          </footer>
        </div>
      </article>
    </li>
  );
}
