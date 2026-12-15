"use client";

import { IconButton } from "@sld/ui/icon-button";
import { ArrowLeft, X } from "lucide-react";
import { useTranslations } from "@/lib/i18n-client";
import { PodConsoleView } from "@/features/clusters/ui/pod-console-view";
import { PodLogView } from "@/features/clusters/ui/pod-log-view";
import { DeployLogView } from "./deploy-log-view";
import { useLogsPanel } from "./logs-context";
import styles from "./logs.module.css";
import { RecentDeploys } from "./recent-deploys";

/** Right-hand panel (a bottom sheet on phones) with live deployment and pod logs. */
export function LogsPanel() {
  const t = useTranslations("logs");
  const logs = useLogsPanel();
  if (!logs?.open) return null;
  const { target } = logs;
  return (
    <aside id="logs-panel" className={styles.panel} aria-label={t("title")}>
      <header className={styles.header}>
        {target && (
          <IconButton label={t("back")} icon={<ArrowLeft size={16} />} onClick={logs.showList} />
        )}
        <h2 className={styles.title}>{target ? target.name : t("title")}</h2>
        <IconButton label={t("close")} icon={<X size={16} />} onClick={logs.close} />
      </header>
      <div className={styles.body}>
        {target && "pod" in target && target.console ? (
          <PodConsoleView key={`console-${JSON.stringify(target.pod)}`} {...target.pod} />
        ) : target && "pod" in target ? (
          <PodLogView key={JSON.stringify(target.pod)} {...target.pod} />
        ) : target && "id" in target ? (
          <DeployLogView key={target.id} deployId={target.id} />
        ) : (
          <RecentDeploys onPick={logs.show} />
        )}
      </div>
    </aside>
  );
}
