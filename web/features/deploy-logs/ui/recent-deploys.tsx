"use client";

import { useDeployments } from "@/features/deployments/lib/use-deployments";
import { Badge } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import type { Deployment } from "@/lib/sld";
import { isRunning } from "../lib/task-log";
import { useTask } from "../lib/use-deploy-log";
import { stateTone } from "./deploy-log-view";
import type { DeployTarget } from "./logs-context";
import styles from "./logs.module.css";

const RECENT = 10;

/** One recent deployment; its state is polled while it runs (no stream per row). */
function RecentRow({ deploy, onPick }: { deploy: Deployment; onPick: (t: DeployTarget) => void }) {
  const t = useTranslations("logs");
  const task = useTask(deploy.task_id);
  const state = task.data?.result.state;
  return (
    <li>
      <button
        type="button"
        className={styles.row}
        aria-label={t("open", { name: deploy.name })}
        onClick={() => onPick({ id: deploy.id, name: deploy.name })}
      >
        <span className={styles.rowHead}>
          <span className={styles.name}>{deploy.name}</span>
          <Badge variant={stateTone(state, isRunning(state))}>{state ?? "…"}</Badge>
        </span>
        <span className={styles.meta}>
          {deploy.action} · {deploy.stack_name} · {deploy.environment}
        </span>
      </button>
    </li>
  );
}

/** The latest deployments, newest first; picking one streams its log. */
export function RecentDeploys({ onPick }: { onPick: (target: DeployTarget) => void }) {
  const t = useTranslations("logs");
  const { data } = useDeployments();
  const recent = [...(data ?? [])]
    .sort((a, b) => (b.updated_at ?? b.created_at).localeCompare(a.updated_at ?? a.created_at))
    .slice(0, RECENT);
  if (recent.length === 0) return <p className={styles.meta}>{t("none")}</p>;
  return (
    <ul className={styles.rows} aria-label={t("recent")}>
      {recent.map((deploy) => (
        <RecentRow key={deploy.id} deploy={deploy} onPick={onPick} />
      ))}
    </ul>
  );
}
