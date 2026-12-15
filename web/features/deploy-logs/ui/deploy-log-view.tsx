"use client";

import { useDeployment } from "@/features/deployments/lib/use-deployments";
import { Badge, Switch } from "@sld/ui";
import Link from "next/link";
import { JumpToBottom, useStickToBottom } from "@sld/ui/stick-to-bottom";
import { useId } from "react";
import { useTranslations } from "@/lib/i18n-client";
import { CopyLogButton } from "@/features/shell/ui/copy-log-button";
import { useDeployLog } from "../lib/use-deploy-log";
import styles from "./logs.module.css";

export const stateTone = (state: string | undefined, running: boolean) =>
  state === "SUCCESS"
    ? "default"
    : running || !state
      ? "secondary"
      : "destructive";

/** One deployment's log, live while its task runs. */
export function DeployLogView({ deployId }: { deployId: number }) {
  const t = useTranslations("logs");
  const followId = useId();
  const common = useTranslations("common");
  const deploy = useDeployment(deployId);
  const { state, running, log } = useDeployLog(deploy.data?.task_id);
  // "Follow the end" is the same pin the reader drops by scrolling up.
  const stick = useStickToBottom<HTMLPreElement>();
  const follow = (on: boolean) =>
    on ? stick.jumpToBottom() : stick.setPinned(false);
  return (
    <div className={styles.view}>
      <div className={styles.bar}>
        <Badge variant={stateTone(state, running)}>{state ?? "…"}</Badge>
        <span className={styles.follow}>
          <Switch
            id={followId}
            checked={stick.pinned}
            onCheckedChange={follow}
          />
          <label htmlFor={followId}>{t("follow")}</label>
        </span>
        <CopyLogButton className="hover:bg-muted" text={log} />
        <Link href={`/deploys/${deployId}`} className={styles.link}>
          {t("details")}
        </Link>
      </div>
      <div className={styles.logFrame}>
        <pre
          ref={stick.ref}
          onScroll={stick.onScroll}
          className={styles.log}
          aria-live={running ? "polite" : "off"}
          tabIndex={0}
        >
          {log || t("empty")}
        </pre>
        <JumpToBottom
          visible={!stick.pinned}
          label={common("jumpToBottom")}
          onClick={() => stick.jumpToBottom()}
        />
      </div>
    </div>
  );
}
