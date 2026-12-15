"use client";

import { useQuery } from "@tanstack/react-query";
import { useId, useState } from "react";
import { Button, Label, Select, Switch } from "@sld/ui";
import { JumpToBottom, useStickToBottom } from "@sld/ui/stick-to-bottom";
import styles from "@/features/deploy-logs/ui/logs.module.css";
import { useTranslations } from "@/lib/i18n-client";
import { useClustersApi } from "../lib/use-clusters";

type Props = { clusterId: string; namespace: string; name: string; containers: string[] };

/** A pod's container log in the logs panel, the same frame as a deployment's;
 *  refreshed every few seconds while following the end. */
export function PodLogView({ clusterId, namespace, name, containers }: Props) {
  const t = useTranslations("clusters");
  const logsCopy = useTranslations("logs");
  const common = useTranslations("common");
  const api = useClustersApi();
  const [container, setContainer] = useState(containers[0] ?? "");
  const [previous, setPrevious] = useState(false);
  const ids = { container: useId(), previous: useId(), follow: useId() };
  const stick = useStickToBottom<HTMLPreElement>();
  const logs = useQuery({
    queryKey: ["cluster-logs", clusterId, namespace, name, container, previous],
    queryFn: () => api.logs(clusterId, namespace, name, container || undefined, previous),
    refetchInterval: stick.pinned && !previous ? 5_000 : false,
    retry: false,
  });
  const follow = (on: boolean) => (on ? stick.jumpToBottom() : stick.setPinned(false));
  return (
    <div className={styles.view}>
      <div className={styles.bar}>
        {containers.length > 1 ? (
          <span className={styles.follow}>
            <Label htmlFor={ids.container}>{t("container")}</Label>
            <Select id={ids.container} onChange={(e) => setContainer(e.target.value)} value={container}>
              {containers.map((c) => <option key={c} value={c}>{c}</option>)}
            </Select>
          </span>
        ) : null}
        <span className={styles.follow}>
          <Switch checked={previous} id={ids.previous} onCheckedChange={setPrevious} />
          <label htmlFor={ids.previous}>{t("previous")}</label>
        </span>
        <span className={styles.follow}>
          <Switch checked={stick.pinned} id={ids.follow} onCheckedChange={follow} />
          <label htmlFor={ids.follow}>{logsCopy("follow")}</label>
        </span>
        <Button onClick={() => void logs.refetch()} size="sm" variant="ghost">{t("refresh")}</Button>
      </div>
      {logs.error ? <p className="text-sm text-destructive" role="alert">{logs.error.message}</p> : null}
      <div className={styles.logFrame}>
        <pre className={styles.log} onScroll={stick.onScroll} ref={stick.ref} tabIndex={0}>
          {logs.data?.text || logsCopy("empty")}
        </pre>
        <JumpToBottom label={common("jumpToBottom")} onClick={() => stick.jumpToBottom()} visible={!stick.pinned} />
      </div>
      {logs.data?.truncated ? <p className="text-xs text-muted-foreground">{t("logsTruncated")}</p> : null}
    </div>
  );
}
