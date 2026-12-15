"use client";

import { useMutation } from "@tanstack/react-query";
import { useId, useState, type FormEvent } from "react";
import { Button, Input, Label, Select } from "@sld/ui";
import styles from "@/features/deploy-logs/ui/logs.module.css";
import { useTranslations } from "@/lib/i18n-client";
import type { ExecResult } from "../lib/api";
import { useClustersApi } from "../lib/use-clusters";

type Props = { clusterId: string; namespace: string; name: string; containers: string[] };
type Entry = { command: string; result?: ExecResult; error?: string };

const transcript = (entries: Entry[]) =>
  entries
    .map(({ command, result, error }) => {
      const output = error ?? `${result?.stdout ?? ""}${result?.stderr ?? ""}`;
      const code = result?.exit_code ? `\n[exit ${result.exit_code}]` : "";
      return `$ ${command}\n${output}${code}`;
    })
    .join("\n");

/** One command at a time in a pod's container, its output in the logs panel's frame.
 *  No terminal and no stdin: each command runs on its own and returns. */
export function PodConsoleView({ clusterId, namespace, name, containers }: Props) {
  const t = useTranslations("clusters.console");
  const clusters = useTranslations("clusters");
  const api = useClustersApi();
  const [container, setContainer] = useState(containers[0] ?? "");
  const [command, setCommand] = useState("");
  const [entries, setEntries] = useState<Entry[]>([]);
  const ids = { container: useId(), command: useId() };
  const run = useMutation({
    mutationFn: (line: string) => api.exec(clusterId, namespace, name, line, container || undefined),
    onSuccess: (result, line) => setEntries((all) => [...all, { command: line, result }]),
    onError: (error, line) => setEntries((all) => [...all, { command: line, error: error.message }]),
  });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (!command.trim() || run.isPending) return;
    run.mutate(command.trim());
    setCommand("");
  };
  return (
    <div className={styles.view}>
      <p className="text-xs text-muted-foreground">{t("hint")}</p>
      <form className={styles.bar} onSubmit={submit}>
        {containers.length > 1 ? (
          <span className={styles.follow}>
            <Label htmlFor={ids.container}>{clusters("container")}</Label>
            <Select id={ids.container} onChange={(e) => setContainer(e.target.value)} value={container}>
              {containers.map((c) => <option key={c} value={c}>{c}</option>)}
            </Select>
          </span>
        ) : null}
        <Label className="sr-only" htmlFor={ids.command}>{t("command")}</Label>
        <Input
          autoComplete="off"
          className="font-mono"
          id={ids.command}
          onChange={(e) => setCommand(e.target.value)}
          placeholder={t("placeholder")}
          spellCheck={false}
          value={command}
        />
        <Button disabled={run.isPending || !command.trim()} size="sm" type="submit">
          {run.isPending ? t("running") : t("run")}
        </Button>
      </form>
      <div className={styles.logFrame}>
        <pre aria-live="polite" className={styles.log} tabIndex={0}>
          {entries.length ? transcript(entries) : t("empty")}
        </pre>
      </div>
    </div>
  );
}
