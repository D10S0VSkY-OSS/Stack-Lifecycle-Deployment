"use client";

import { Badge, Button, Card } from "@sld/ui";
import { OpenLogsButton } from "@/features/deploy-logs/ui/open-logs-button";
import { useTranslations } from "@/lib/i18n-client";
import { RUN_VARIANT, type RunNode } from "../../types";
import { useRunActions } from "../use-run-actions";

const RETRYABLE = new Set(["FAILED", "BLOCKED"]);

function Actions({ node, runId }: { node: RunNode; runId: number }) {
  const t = useTranslations("workflows");
  const { approve, reject, retry, error } = useRunActions(runId);
  const busy = approve.isPending || reject.isPending || retry.isPending;
  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap gap-2">
        {node.status === "PENDING_APPROVAL" ? (
          <>
            <Button disabled={busy} onClick={() => approve.mutate(node.key)} size="sm">{t("approve")}</Button>
            <Button disabled={busy} onClick={() => reject.mutate(node.key)} size="sm" variant="outline">{t("reject")}</Button>
          </>
        ) : null}
        {RETRYABLE.has(node.status) ? (
          <Button disabled={busy} onClick={() => retry.mutate(node.key)} size="sm" variant="outline">{t("retry")}</Button>
        ) : null}
        {node.deploy_id ? <OpenLogsButton deployId={node.deploy_id} name={node.name ?? node.key} /> : null}
      </div>
      {error ? <p className="text-sm text-destructive" role="alert">{String((error as Error).message)}</p> : null}
    </div>
  );
}

/** The selected step of a run: status, who approves, error, outputs, actions. */
export function RunNodePanel({ node, runId }: { node: RunNode | null; runId: number }) {
  const t = useTranslations("workflows");
  if (!node) return <Card className="p-4 text-sm text-muted-foreground">{t("noSelection")}</Card>;
  return (
    <Card aria-labelledby="run-node-title" className="flex flex-col gap-3 p-4" role="region">
      <h2 className="flex items-center gap-2 text-sm font-semibold" id="run-node-title">
        {t("nodeDetail")}: <span className="font-mono">{node.name ?? node.key}</span>
      </h2>
      <div className="flex flex-wrap gap-2">
        <Badge variant="secondary">{t(`kinds.${node.kind ?? "stack"}`)}</Badge>
        <Badge variant={RUN_VARIANT[node.status] ?? "secondary"}>{t(`statuses.${node.status}`)}</Badge>
      </div>
      {node.approvers?.length ? <p className="text-xs">{t("approvers")}: {node.approvers.join(", ")}</p> : null}
      {node.error ? <p className="text-sm text-destructive">{node.error}</p> : null}
      {node.outputs ? (
        <pre className="max-h-48 overflow-auto rounded bg-muted p-2 text-xs">{JSON.stringify(node.outputs, null, 2)}</pre>
      ) : null}
      <Actions node={node} runId={runId} />
    </Card>
  );
}
